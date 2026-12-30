`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [1:0] d0,d1,d2,d3,sel; wire [1:0] rr,dd; integer errors=0,samples=0,i;
    RefModule r(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(rr));
    TopModule d(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(dd));
    task chk; begin samples=samples+1; if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t",$time); errors=errors+1; end end endtask
    initial begin
        d0=0;d1=0;d2=0;d3=0;sel=0; @(negedge clk);
        for(i=0;i<400;i=i+1) begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=$urandom; #1; chk; @(negedge clk); end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
