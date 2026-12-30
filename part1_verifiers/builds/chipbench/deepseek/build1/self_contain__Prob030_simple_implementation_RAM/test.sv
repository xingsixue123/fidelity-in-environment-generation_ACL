`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,read_en,write_en; reg [7:0] read_addr,write_addr; reg [3:0] write_data;
    wire [3:0] rd_r,rd_d;
    wire [3:0] all_r=rd_r, all_d=rd_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rd_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rd_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b re=%b we=%b ra=%h wa=%h wd=%h ref=%h dut=%h",$time,rst_n,read_en,write_en,read_addr,write_addr,write_data,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        // initial contents must read as zero
        for(i=0;i<8;i=i+1) begin @(negedge clk); write_en=0; read_en=1; read_addr=i[7:0]; end
        @(negedge clk); read_en=0;
        repeat(2) @(negedge clk);
        // write all 8 locations then read all
        for(i=0;i<8;i=i+1) begin @(negedge clk); write_en=1; write_addr=i[7:0]; write_data=i+1; read_en=0; end
        @(negedge clk); write_en=0;
        for(i=0;i<8;i=i+1) begin @(negedge clk); read_en=1; read_addr=i[7:0]; end
        @(negedge clk); read_en=0;
        repeat(4) @(negedge clk);
        // simultaneous read/write different addresses
        for(i=0;i<300;i=i+1) begin
            @(negedge clk);
            read_en=$urandom; write_en=$urandom;
            read_addr=$urandom%8; write_addr=$urandom%8;
            if(read_addr==write_addr) write_addr=(read_addr+1)%8;
            write_data=$urandom;
        end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
