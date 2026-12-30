`timescale 1ns/1ps
module tb;
    reg [3:0] A_in,B_in; reg C_1;
    wire [3:0] S_r,S_d; wire CO_r,CO_d;
    wire [5:0] all_r={S_r,CO_r}, all_d={S_d,CO_d};
    RefModule r(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_r),.CO(CO_r));
    TopModule d(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_d),.CO(CO_d));
    integer errors=0,samples=0,i;
    task check; begin
        samples=samples+1;
        if(all_r!==all_d) begin errors=errors+1; if(errors<=10) $display("MISMATCH t=%0t A=%b B=%b C=%b ref=%b dut=%b",$time,A_in,B_in,C_1,all_r,all_d); end
    end endtask
    initial begin
        for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i[8:0]; #1; check; end
        for(i=0;i<500;i=i+1) begin A_in=$urandom;B_in=$urandom;C_1=$urandom; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
