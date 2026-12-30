`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,read_en,write_en;logic [7:0] read_addr,write_addr;logic [3:0] write_data;wire [3:0] read_data,rread_data;integer errors=0,samples=0,i;
    RefModule refm(.*,.read_data(rread_data));TopModule dut(.*);
    initial begin rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<8;i=i+1)begin @(negedge clk);write_en=1;write_addr=i;write_data=i*3;read_en=1;read_addr=i;end
        repeat(800)begin @(negedge clk);write_en=$urandom;read_en=$urandom;write_addr=$urandom;read_addr=$urandom;write_data=$urandom;if($urandom_range(0,3)==0)read_addr=write_addr;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(read_data!==rread_data)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(read_data!==rread_data)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
