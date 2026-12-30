`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,valid_a=0,ready_b=0;
    reg [7:0] data_in=0;
    wire rra,rvb,dra,dvb;
    wire [9:0] rdo,ddo;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(rra),.valid_b(rvb),.data_out(rdo));
    TopModule d(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(dra),.valid_b(dvb),.data_out(ddo));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if({rra,rvb,rdo}!==({rra,rvb,rdo}^{dra,dvb,ddo}^{rra,rvb,rdo}))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<2000;i=i+1)begin
            @(negedge clk);data_in=$urandom;valid_a=$urandom_range(0,3)!=0;
            ready_b=(i%47<12)?0:$urandom_range(0,3)!=0;
        end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        repeat(100)begin @(negedge clk);data_in=$urandom;valid_a=1;ready_b=1;end
        #2 $finish;
    end
    initial begin #50000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
