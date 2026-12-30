`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,set,boost; reg [9:0] money; wire [9:0] rr,rd; wire yr,yd,redr,redd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rr),.yellow(yr),.red(redr));
    TopModule d(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rd),.yellow(yd),.red(redd));
    task chk; begin
        samples=samples+1;
        if({rr,yr,redr} !== ({rr,yr,redr} ^ {rd,yd,redd} ^ {rr,yr,redr})) begin
            if(errors==0) $display("First mismatch at %0t ref=%0d/%b%b dut=%0d/%b%b",$time,rr,yr,redr,rd,yd,redd); errors=errors+1;
        end
    end endtask
    initial begin
        rst_n=0; money=0; set=0; boost=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<800;i=i+1) begin
            @(negedge clk); money=$urandom; set=($urandom%3)==0; boost=$urandom&1;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<200;i=i+1) begin
            @(negedge clk); money=$urandom; set=($urandom%4)==0; boost=$urandom&1;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #300000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
