`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg A,B,Ci; wire D1,Co1,D2,Co2; integer errors=0,samples=0,i;
    RefModule r(.A(A),.B(B),.Ci(Ci),.D(D1),.Co(Co1));
    TopModule d(.A(A),.B(B),.Ci(Ci),.D(D2),.Co(Co2));
    always @(posedge clk) begin #1; samples=samples+1; if({D1,Co1}!=={D2,Co2}) begin errors=errors+1; if(errors<5) $display("bad A=%b B=%b Ci=%b ref=%b%b dut=%b%b",A,B,Ci,D1,Co1,D2,Co2); end end
    initial begin A=0;B=0;Ci=0; for(i=0;i<8;i=i+1) begin @(negedge clk); {A,B,Ci}=i[2:0]; end repeat(3) @(negedge clk); $finish; end
    initial begin #10000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
