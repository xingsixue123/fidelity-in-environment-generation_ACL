`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [7:0] A,B; reg [1:0] op; wire [7:0] rr,dd; integer errors=0,samples=0,i;
    RefModule r(.in_A(A),.in_B(B),.in_operation(op),.out_c(rr));
    TopModule d(.in_A(A),.in_B(B),.in_operation(op),.out_c(dd));
    task chk; begin samples=samples+1; if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t op=%b A=%h B=%h ref=%h dut=%h",$time,op,A,B,rr,dd); errors=errors+1; end end endtask
    initial begin
        A=0;B=0;op=0; @(negedge clk);
        for(i=0;i<300;i=i+1) begin A=$urandom; B=$urandom; op=$urandom; #1; chk; @(negedge clk); end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
