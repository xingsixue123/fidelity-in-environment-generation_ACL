`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg read_en=0;
reg write_en=0;
reg [7:0] read_addr=0;
reg [7:0] write_addr=0;
reg [3:0] write_data=0;
wire [3:0] read_data_ref, read_data_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((read_data_ref !== read_data_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask
task tick;
 begin
   #2; check;
   clk=1; #2; check;
   clk=0; #2; check;
 end
endtask
task reset_again;
 begin
   rst_n=0; #1; check;
   repeat(3) tick;
   rst_n=1; #1; check;
 end
endtask

initial begin
rst_n=1; #1; rst_n=0;
clk=1; #2; clk=0; #2; checking=1; check;
repeat(2) tick;
rst_n=1; #2; check;
read_en=1;for(i=0;i<8;i=i+1) begin read_addr=i;tick;end
write_en=1;for(i=0;i<128;i=i+1) begin write_addr=i%8;read_addr=write_addr;write_data=i/8;tick;end
repeat(1000) begin read_en=random_word();write_en=random_word();read_addr=random_word()%8;write_addr=random_word()%8;write_data=random_word();tick;end
write_en=0;read_en=0;reset_again;read_en=1;for(i=0;i<8;i=i+1) begin read_addr=i;tick;end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

