`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,read_en,write_en; reg [7:0] read_addr,write_addr; reg [3:0] write_data; wire [3:0] rd1,rd2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rd1));
    TopModule d(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rd2));
    always @(posedge clk) begin #1; samples=samples+1; if(rd1!==rd2) begin errors=errors+1; if(errors<5) $display("bad t=%0t re=%b we=%b ra=%h wa=%h wd=%h ref=%h dut=%h",$time,read_en,write_en,read_addr,write_addr,write_data,rd1,rd2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(rd1!==rd2) errors=errors+1; end
    initial begin
        rst_n=0; read_en=0; write_en=0; read_addr=0; write_addr=0; write_data=0; repeat(3) @(negedge clk); rst_n=1;
        @(negedge clk); read_en=1;
        for(i=0;i<8;i=i+1) begin @(negedge clk); read_addr=i; end
        @(negedge clk); read_en=0;
        for(i=0;i<8;i=i+1) begin @(negedge clk); write_en=1; write_addr=i; write_data=i*3+1; end
        @(negedge clk); write_en=0; read_en=1; read_addr=0;
        repeat(10) @(negedge clk); read_addr=7;
        repeat(10) @(negedge clk); read_en=0; read_addr=3;
        for(i=0;i<200;i=i+1) begin
            @(negedge clk); read_en=$urandom; write_en=$urandom; read_addr=$urandom; write_addr=$urandom; write_data=$urandom;
            if (read_en && write_en && read_addr[2:0] == write_addr[2:0]) write_addr[2:0] = read_addr[2:0] ^ 3'b011;
        end
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(4) @(negedge clk); $finish;
    end
    initial begin #40000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
