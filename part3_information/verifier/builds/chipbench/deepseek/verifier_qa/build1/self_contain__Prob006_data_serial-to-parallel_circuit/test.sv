`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, valid_a, data_a; wire ready_r,valid_r,ready_d,valid_d; wire [5:0] db_r,db_d;
    integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_r),.valid_b(valid_r),.data_b(db_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_d),.valid_b(valid_d),.data_b(db_d));
    task chk; begin
        samples=samples+1;
        if({ready_r,valid_r,db_r} !== ({ready_r,valid_r,db_r} ^ {ready_d,valid_d,db_d} ^ {ready_r,valid_r,db_r})) begin
            if(errors==0) $display("First mismatch at %0t ref=%b/%b/%h dut=%b/%b/%h",$time,ready_r,valid_r,db_r,ready_d,valid_d,db_d); errors=errors+1;
        end
    end endtask
    initial begin
        rst_n=0; valid_a=1; data_a=1;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<50;i=i+1) begin
            @(negedge clk); valid_a=1; data_a=$urandom;
            @(posedge clk); #1; chk;
        end
        for(i=0;i<200;i=i+1) begin
            @(negedge clk); valid_a=($urandom%4)!=0; data_a=$urandom;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1; valid_a=1;
        for(i=0;i<50;i=i+1) begin
            @(negedge clk); data_a=$urandom;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
