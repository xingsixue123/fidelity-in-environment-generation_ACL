`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,pass_request=0;wire[7:0]rc,dc;wire rr,ry,rg,dr,dy,dg;
    integer errors=0,samples=0,i;
    always #2 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(rc),.red(rr),.yellow(ry),.green(rg));
    TopModule d(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(dc),.red(dr),.yellow(dy),.green(dg));
    always @(posedge clk or negedge clk or negedge rst_n)begin #0.2;samples=samples+1;if({rc,rr,ry,rg}!==({rc,rr,ry,rg}^{dc,dr,dy,dg}^{rc,rr,ry,rg}))errors=errors+1;end
    initial begin
        #1 rst_n=1;repeat(5)@(negedge clk);
        for(i=0;i<1500;i=i+1)begin
            @(negedge clk);pass_request=(i%173<20)||($urandom_range(0,39)==0);
        end
        @(negedge clk);rst_n=0;#0.5;@(negedge clk);rst_n=1;
        repeat(200)begin @(negedge clk);pass_request=$urandom_range(0,9)==0;end
        #0.5 $finish;
    end
    initial begin #15000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
