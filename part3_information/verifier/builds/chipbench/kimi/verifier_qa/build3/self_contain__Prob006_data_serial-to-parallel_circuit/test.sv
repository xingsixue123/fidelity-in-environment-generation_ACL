`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,valid_a=0,data_a=0;
    wire rra,rvb,dra,dvb;
    wire [5:0] rdb,ddb;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(rra),.valid_b(rvb),.data_b(rdb));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(dra),.valid_b(dvb),.data_b(ddb));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if({rra,rvb,rdb}!==({rra,rvb,rdb}^{dra,dvb,ddb}^{rra,rvb,rdb}))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<1000;i=i+1)begin @(negedge clk);valid_a=($urandom_range(0,3)!=0);data_a=$urandom;end
        @(negedge clk);rst_n=0;valid_a=1;#2;@(negedge clk);rst_n=1;
        repeat(50)begin @(negedge clk);valid_a=1;data_a=$urandom;end
        #2 $finish;
    end
    initial begin #30000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
