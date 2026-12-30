`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,read_en,write_en;reg[7:0]read_addr,write_addr;reg[3:0]write_data;wire[3:0]read_data,rread_data;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rread_data));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(read_data!==rread_data)errors=errors+1;end endtask
  initial begin rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;#1;samples=samples+1;if(read_data!==rread_data)errors=errors+1;tick;rst_n=1;
    write_en=1;read_en=1;for(i=0;i<8;i=i+1)begin write_addr=i;read_addr=i;write_data=15-i;tick;end
    write_en=0;for(i=0;i<8;i=i+1)begin read_addr=7-i;tick;end
    read_addr=8;write_addr=8;write_en=1;write_data=4'ha;tick;read_en=0;read_addr=0;tick;
    for(i=0;i<400;i=i+1)begin read_en=$urandom;write_en=$urandom;read_addr=$urandom;write_addr=$urandom;write_data=$urandom;if(i%101==0)rst_n=0;else if(i%101==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
