`timescale 1ns/1ps
module tb;
reg [8-1:0] in_A = '0;
reg [8-1:0] in_B = '0;
reg [2-1:0] in_operation = '0;
wire [8-1:0] out_c_ref, out_c_dut;
RefModule reference (
    .in_A(in_A),
    .in_B(in_B),
    .in_operation(in_operation),
    .out_c(out_c_ref)
);
TopModule candidate (
    .in_A(in_A),
    .in_B(in_B),
    .in_operation(in_operation),
    .out_c(out_c_dut)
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
if ({out_c_ref} !== {out_c_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {out_c_ref}, {out_c_dut});
            end
        end
    end
endtask

initial begin
enabled=1; for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; #1; check(); end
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
