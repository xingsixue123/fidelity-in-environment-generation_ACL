`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [7:0] A; wire [15:0] rr,dd; integer errors=0,samples=0,i;
    RefModule r(.A(A),.B(rr));
    TopModule d(.A(A),.B(dd));
    task chk; begin samples=samples+1; if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t A=%h ref=%h dut=%h",$time,A,rr,dd); errors=errors+1; end end endtask
    initial begin
        A=0; @(negedge clk);
        for(i=0;i<256;i=i+1) begin A=i; #1; chk; @(negedge clk); end
        for(i=0;i<200;i=i+1) begin A=$urandom; #1; chk; @(negedge clk); end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
