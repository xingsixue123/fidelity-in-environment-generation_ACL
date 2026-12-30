`timescale 1ns/1ps
module tb;
reg [2-1:0] d0 = '0;
reg [2-1:0] d1 = '0;
reg [2-1:0] d2 = '0;
reg [2-1:0] d3 = '0;
reg [2-1:0] sel = '0;
wire [2-1:0] mux_out_ref, mux_out_dut;
RefModule reference (
    .d0(d0),
    .d1(d1),
    .d2(d2),
    .d3(d3),
    .sel(sel),
    .mux_out(mux_out_ref)
);
TopModule candidate (
    .d0(d0),
    .d1(d1),
    .d2(d2),
    .d3(d3),
    .sel(sel),
    .mux_out(mux_out_dut)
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
if ({mux_out_ref} !== {mux_out_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {mux_out_ref}, {mux_out_dut});
            end
        end
    end
endtask

initial begin
enabled=1; for(i=0;i<1024;i=i+1) begin {d0,d1,d2,d3,sel}=i; #1; check(); end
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
