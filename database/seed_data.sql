-- SAMPLE DATA ONLY. These are invented suppliers, not real businesses.
INSERT INTO categories(name,module) VALUES('Equipment','business'),('Raw materials','construction'),('Catering','events');
INSERT INTO suppliers(name,verified,is_sample,rating) VALUES('Sample Equipment Co.',0,1,4.4),('Sample Builders Mart',0,1,4.1),('Sample Caterers',0,1,4.6);
INSERT INTO supplier_addresses(supplier_id,address,city,lat,lng) VALUES(1,'Sample address 1','Hyderabad',17.4401,78.3489),(2,'Sample address 2','Hyderabad',17.3850,78.4867),(3,'Sample address 3','Hyderabad',17.4948,78.3996);
INSERT INTO products(supplier_id,category_id,name,description,price,delivery_charge) VALUES(1,1,'Coffee machine','Sample listing',45000,500),(1,1,'Display counter','Sample listing',18000,400),(2,2,'Cement (50 kg bag)','Sample listing',380,60),(2,2,'TMT steel (per kg)','Sample listing',65,60),(3,3,'Catering (per guest)','Sample listing',450,0);
