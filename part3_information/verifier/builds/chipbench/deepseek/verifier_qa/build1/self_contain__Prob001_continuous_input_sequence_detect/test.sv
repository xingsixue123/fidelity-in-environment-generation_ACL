`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,a; wire mr,md; integer errors=0,samples=0,i; reg [15:0] seq;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.match(mr));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.match(md));
    task chk; begin samples=samples+1; if(mr !== (mr ^ md ^ mr)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,mr,md); errors=errors+1; end end endtask
    initial begin
        rst_n=0; a=0; seq=16'b0_1_1_1_0_0_0_1_0_1_1_1_0_0_0_1;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=15;i>=0;i=i-1) begin @(negedge clk); a=seq[i]; @(posedge clk); #1; chk; end
        for(i=0;i<500;i=i+1) begin @(negedge clk); a=$urandom&1; @(posedge clk); #1; chk; end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<80;i=i+1) begin @(negedge clk); a=$urandom&1; @(posedge clk); #1; chk; end
        // directed async-reset check with match high
        @(negedge clk); rst_n=0; @(posedge clk); @(negedge clk); rst_n=1;
        for (i=7;i>=0;i=i-1) begin
            a = (i==7)?0:(i==6)?1:(i==5)?1:(i==4)?1:(i==3)?0:(i==2)?0:(i==1)?0:1;
            @(posedge clk); #1; chk;
            if (i!=0) @(negedge clk);
        end
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=0; #2; rst_n=1; #1; chk;
        @(posedge clk); #1; chk;
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
