`timescale 1ns/1ps
module tb;
reg [8-1:0] A = '0;
wire [16-1:0] B_ref, B_dut;
RefModule reference (
    .A(A),
    .B(B_ref)
);
TopModule candidate (
    .A(A),
    .B(B_dut)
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
if ({B_ref} !== {B_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {B_ref}, {B_dut});
            end
        end
    end
endtask

initial begin
enabled=1; for(i=0;i<256;i=i+1) begin A=i; #1; check(); end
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
