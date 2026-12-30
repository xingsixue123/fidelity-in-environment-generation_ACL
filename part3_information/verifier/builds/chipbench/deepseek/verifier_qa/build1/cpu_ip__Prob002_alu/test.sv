`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [31:0] A,B; reg [3:0] op; wire [31:0] rr,dd; integer errors=0,samples=0,i; integer o;
    RefModule r(.SrcA(A),.SrcB(B),.Operation(op),.ALUResult(rr));
    TopModule d(.SrcA(A),.SrcB(B),.Operation(op),.ALUResult(dd));
    task chk; begin
        samples=samples+1;
        if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t op=%h A=%h B=%h ref=%h dut=%h",$time,op,A,B,rr,dd); errors=errors+1; end
    end endtask
    initial begin
        A=0;B=0;op=0;
        @(negedge clk);
        for(i=0;i<400;i=i+1) begin
            o=$urandom_range(0,14); if(o>=11) o=o+1; op=o[3:0];
            A=$urandom; B=$urandom;
            #1; chk; @(negedge clk);
        end
        // signed corner cases
        op=4'b1100; A=32'h80000000; B=32'h7fffffff; #1; chk; @(negedge clk);
        op=4'b0111; A=32'h80000000; B=32'd4; #1; chk; @(negedge clk);
        op=4'b0100; A=32'h12345678; B=32'd31; #1; chk; @(negedge clk);
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
