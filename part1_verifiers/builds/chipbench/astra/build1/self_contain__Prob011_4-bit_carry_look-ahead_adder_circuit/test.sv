`timescale 1ns/1ps
module tb;
reg [4-1:0] A_in = '0;
reg [4-1:0] B_in = '0;
reg C_1 = '0;
wire [4-1:0] S_ref, S_dut;
wire CO_ref, CO_dut;
RefModule reference (
    .A_in(A_in),
    .B_in(B_in),
    .C_1(C_1),
    .S(S_ref),
    .CO(CO_ref)
);
TopModule candidate (
    .A_in(A_in),
    .B_in(B_in),
    .C_1(C_1),
    .S(S_dut),
    .CO(CO_dut)
);
integer errors=0, samples=0;
reg enabled=0, done=0;
integer i,j,k;
reg [31:0] rng=32'hc0ffee31;
function [31:0] rnd;
    input dummy;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        rnd=rng;
    end
endfunction
// Compare after delta-cycle and nonblocking updates have settled.
task check;
    begin
        if(enabled) begin
            samples=samples+1;
if ({S_ref,CO_ref} !== {S_dut,CO_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {S_ref,CO_ref}, {S_dut,CO_dut});
            end
        end
    end
endtask

initial begin
enabled=1; for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; #1; check(); end
done=1; $finish;
end
initial begin
    #100000000; $display("TIMEOUT"); $finish;
end
final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
end
endmodule
