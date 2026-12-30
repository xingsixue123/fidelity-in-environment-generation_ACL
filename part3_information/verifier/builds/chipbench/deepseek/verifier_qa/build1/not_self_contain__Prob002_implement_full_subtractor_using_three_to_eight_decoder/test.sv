`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg A,B,Ci; wire Dr,Dd,Cr,Cd; integer errors=0,samples=0,i;
    RefModule r(.A(A),.B(B),.Ci(Ci),.D(Dr),.Co(Cr));
    TopModule d(.A(A),.B(B),.Ci(Ci),.D(Dd),.Co(Cd));
    task chk; begin samples=samples+1; if({Dr,Cr} !== ({Dr,Cr} ^ {Dd,Cd} ^ {Dr,Cr})) begin if(errors==0) $display("First mismatch at %0t",$time); errors=errors+1; end end endtask
    initial begin
        A=0;B=0;Ci=0; @(negedge clk);
        for(i=0;i<8;i=i+1) begin {A,B,Ci}=i[2:0]; #1; chk; @(negedge clk); end
        for(i=0;i<100;i=i+1) begin {A,B,Ci}=$urandom; #1; chk; @(negedge clk); end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
