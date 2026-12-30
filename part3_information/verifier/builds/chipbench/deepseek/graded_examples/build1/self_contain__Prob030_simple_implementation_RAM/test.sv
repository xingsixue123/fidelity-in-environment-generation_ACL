`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, read_en, write_en;
    reg [7:0] read_addr, write_addr;
    reg [3:0] write_data;
    wire [3:0] read_r, read_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_d));
    task check; begin
        samples=samples+1;
        if(read_d!==read_r) begin
            if(errors<5) $display("MISMATCH at %0t: re=%b we=%b ra=%0d wa=%0d wd=%h ref=%h dut=%h",$time,read_en,write_en,read_addr,write_addr,write_data,read_r,read_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; read_en=0; write_en=0; read_addr=0; write_addr=0; write_data=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        // Immediately after reset all locations must read as zero.
        read_en=1; write_en=0;
        for(i=0;i<8;i=i+1) begin @(negedge clk); read_addr=i; end
        @(negedge clk); read_en=0;
        for(i=0;i<8;i=i+1) begin @(negedge clk); write_en=1; write_addr=i; write_data=i*3+1; end
        @(negedge clk); write_en=0;
        for(i=0;i<8;i=i+1) begin @(negedge clk); read_en=1; read_addr=i; end
        @(negedge clk); read_en=0;
        for(i=0;i<2000;i=i+1) begin
            @(negedge clk);
            read_en=$urandom; write_en=$urandom;
            read_addr=$urandom%8; write_addr=$urandom%8; write_data=$urandom;
        end
        @(negedge clk); rst_n=0; #1; check;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
