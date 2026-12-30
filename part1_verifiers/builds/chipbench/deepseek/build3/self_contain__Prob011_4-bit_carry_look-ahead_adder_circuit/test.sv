`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [3:0] A_in,B_in; reg C_1; wire [3:0] S1,S2; wire CO1,CO2; integer errors=0,samples=0,i;
    RefModule r(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S1),.CO(CO1));
    TopModule d(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S2),.CO(CO2));
    always @(posedge clk) begin #1; samples=samples+1; if({S1,CO1}!=={S2,CO2}) begin errors=errors+1; if(errors<5) $display("bad A=%h B=%h cin=%b ref=%h/%b dut=%h/%b",A_in,B_in,C_1,S1,CO1,S2,CO2); end end
    initial begin
        A_in=0; B_in=0; C_1=0;
        for(i=0;i<512;i=i+1) begin @(negedge clk); A_in=i[3:0]; B_in=(i>>4); C_1=i[8]; end
        repeat(3) @(negedge clk); $finish;
    end
    initial begin #10000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
