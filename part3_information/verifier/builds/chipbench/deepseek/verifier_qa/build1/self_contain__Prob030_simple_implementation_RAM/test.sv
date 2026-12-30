`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,re,we; reg [7:0] ra,wa; reg [3:0] wd; wire [3:0] rr,dd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.read_en(re),.write_en(we),.read_addr(ra),.write_addr(wa),.write_data(wd),.read_data(rr));
    TopModule d(.clk(clk),.rst_n(rst_n),.read_en(re),.write_en(we),.read_addr(ra),.write_addr(wa),.write_data(wd),.read_data(dd));
    task chk; begin samples=samples+1; if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t ref=%h dut=%h",$time,rr,dd); errors=errors+1; end end endtask
    initial begin
        rst_n=0; re=0; we=0; ra=0; wa=0; wd=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<8;i=i+1) begin @(negedge clk); re=1; we=0; ra=i; @(posedge clk); #1; chk; end
        for(i=0;i<8;i=i+1) begin @(negedge clk); re=0; we=1; wa=i; wd=i; @(posedge clk); #1; chk; end
        for(i=0;i<8;i=i+1) begin @(negedge clk); re=1; we=0; ra=i; @(posedge clk); #1; chk; end
        for(i=0;i<8;i=i+1) begin @(negedge clk); re=1; we=1; ra=i; wa=i; wd=~i[3:0]; @(posedge clk); #1; chk; end
        for(i=0;i<800;i=i+1) begin
            @(negedge clk); re=$urandom&1; we=$urandom&1; ra=$urandom_range(0,7); wa=$urandom_range(0,7); wd=$urandom;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); re=0; we=0; rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<8;i=i+1) begin @(negedge clk); re=0; we=1; wa=i; wd=i+1; @(posedge clk); #1; chk; end
        for(i=0;i<300;i=i+1) begin
            @(negedge clk); re=$urandom&1; we=$urandom&1; ra=$urandom_range(0,7); wa=$urandom_range(0,7); wd=$urandom;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #300000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
