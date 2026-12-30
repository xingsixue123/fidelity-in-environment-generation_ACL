`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst;
    reg [31:0] excepttype_i;
    reg [31:0] cp0_epc_i;
    reg stallreq_from_if;
    reg stallreq_from_id;
    reg stallreq_from_ex;
    reg stallreq_from_mem;
    wire [31:0] new_pc;
    wire flush;
    wire [5:0] stall;
    wire [31:0] new_pc_ref;
    wire [31:0] new_pc_dut;
    wire flush_ref;
    wire flush_dut;
    wire [5:0] stall_ref;
    wire [5:0] stall_dut;

    RefModule ref_i (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref));
    TopModule dut_i (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({new_pc_ref, flush_ref, stall_ref} !== {new_pc_dut, flush_dut, stall_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst=1;excepttype_i=0;cp0_epc_i=0;stallreq_from_if=0;stallreq_from_id=0;stallreq_from_ex=0;stallreq_from_mem=0;check;rst=0;
for(i=0;i<16;i=i+1)begin excepttype_i=i;cp0_epc_i=$urandom;check;end
excepttype_i=32'hffffffff;check;excepttype_i=0;
repeat(1000)begin rst=($urandom%20==0);excepttype_i=($urandom%3==0)?$urandom:0;cp0_epc_i=$urandom;{stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
