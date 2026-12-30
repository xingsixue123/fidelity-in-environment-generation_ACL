`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,pass_request; wire [7:0] cr,cd; wire rr,yr,gr,rd,yd,gd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(cr),.red(rr),.yellow(yr),.green(gr));
    TopModule d(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(cd),.red(rd),.yellow(yd),.green(gd));
    task chk; begin
        samples=samples+1;
        if({cr,rr,yr,gr} !== ({cr,rr,yr,gr} ^ {cd,rd,yd,gd} ^ {cr,rr,yr,gr})) begin
            if(errors==0) $display("First mismatch at %0t ref=%0d/%b%b%b dut=%0d/%b%b%b",$time,cr,rr,yr,gr,cd,rd,yd,gd); errors=errors+1;
        end
    end endtask
    initial begin
        rst_n=0; pass_request=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<400;i=i+1) begin
            @(negedge clk); pass_request=($urandom%8)==0;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); pass_request=0; rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<120;i=i+1) begin
            @(negedge clk); pass_request=($urandom%3)==0;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #300000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
