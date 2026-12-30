`timescale 1ns/1ps
module tb;
reg A = '0;
reg B = '0;
reg Ci = '0;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule reference (
    .A(A),
    .B(B),
    .Ci(Ci),
    .D(D_ref),
    .Co(Co_ref)
);
TopModule candidate (
    .A(A),
    .B(B),
    .Ci(Ci),
    .D(D_dut),
    .Co(Co_dut)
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
if ({D_ref,Co_ref} !== {D_dut,Co_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {D_ref,Co_ref}, {D_dut,Co_dut});
            end
        end
    end
endtask

initial begin
enabled=1; for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; #1; check(); end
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
