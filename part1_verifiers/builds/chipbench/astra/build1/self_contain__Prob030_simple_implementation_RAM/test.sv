`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg read_en = '0;
reg write_en = '0;
reg [8-1:0] read_addr = '0;
reg [8-1:0] write_addr = '0;
reg [4-1:0] write_data = '0;
wire [4-1:0] read_data_ref, read_data_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .read_en(read_en),
    .write_en(write_en),
    .read_addr(read_addr),
    .write_addr(write_addr),
    .write_data(write_data),
    .read_data(read_data_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .read_en(read_en),
    .write_en(write_en),
    .read_addr(read_addr),
    .write_addr(write_addr),
    .write_data(write_data),
    .read_data(read_data_dut)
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
if ({read_data_ref} !== {read_data_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {read_data_ref}, {read_data_dut});
            end
        end
    end
endtask
task tick;
    begin
        #1; check(); #3; clk=1; #1; check();
        #4; clk=0; #1; check();
    end
endtask

initial begin
rst_n=0; repeat(2) tick(); enabled=1; #1; check(); rst_n=1;
read_en=1; for(i=0;i<8;i=i+1) begin read_addr=i; tick(); end
for(k=0;k<16;k=k+1) begin
 write_en=1;
 for(i=0;i<8;i=i+1) begin write_addr=i; read_addr=i; write_data=k^i; tick(); tick(); end
 write_en=0; for(i=0;i<8;i=i+1) begin read_addr=i; tick(); end
end
for(i=0;i<1000;i=i+1) begin read_en=rnd(0); write_en=rnd(0); read_addr=rnd(0)%8; write_addr=rnd(0)%8; write_data=rnd(0); tick(); end
// Only the output reset is unambiguous for subsequent resets; overwrite all RAM before reading.
rst_n=0; read_en=0; #1; check(); tick(); rst_n=1;
write_en=1; for(i=0;i<8;i=i+1) begin write_addr=i; write_data=15-i; tick(); end
write_en=0; read_en=1; for(i=0;i<8;i=i+1) begin read_addr=i; tick(); end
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
