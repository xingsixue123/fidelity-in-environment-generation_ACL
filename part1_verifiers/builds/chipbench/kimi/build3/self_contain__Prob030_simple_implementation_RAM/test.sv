`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,read_en,write_en;logic[7:0]read_addr,write_addr;logic[3:0]write_data;wire[3:0]read_data,rread_data;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,read_en,write_en,read_addr,write_addr,write_data,read_data);
  TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rread_data));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if(read_data!==rread_data)errors=errors+1;end
  initial begin rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;@(negedge clk);rst_n=1;
    for(k=0;k<1000;k=k+1)begin read_en=$urandom;write_en=$urandom;read_addr=$urandom;write_addr=(k%7==0)?read_addr:$urandom;write_data=$urandom;if(k%157==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
