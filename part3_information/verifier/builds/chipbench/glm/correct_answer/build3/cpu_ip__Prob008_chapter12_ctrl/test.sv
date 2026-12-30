`timescale 1 ps/1 ps

module stimulus_gen (
    output logic rst,
    output logic [31:0] excepttype_i,
    output logic [31:0] cp0_epc_i,
    output logic stallreq_from_if,
    output logic stallreq_from_id,
    output logic stallreq_from_ex,
    output logic stallreq_from_mem,
    input wire [31:0] new_pc,
    input wire flush,
    input wire [5:0] stall
);
    initial begin
        integer k;
        rst <= 1; excepttype_i <= 0; cp0_epc_i <= 0; stallreq_from_if <= 0; stallreq_from_id <= 0; stallreq_from_ex <= 0; stallreq_from_mem <= 0; #2;
        rst <= 0;
        for (k=0; k<32; k=k+1) begin excepttype_i <= k; cp0_epc_i <= 32'h100 + k; #2; end
        repeat (500) begin excepttype_i <= $urandom & 31; cp0_epc_i <= $urandom; stallreq_from_if <= $urandom & 1; stallreq_from_id <= $urandom & 1; stallreq_from_ex <= $urandom & 1; stallreq_from_mem <= $urandom & 1; #2; end
        rst <= 1; excepttype_i <= 8; #2;
        #2;
    end
endmodule

module tb;
     logic rst;
     logic [31:0] excepttype_i;
     logic [31:0] cp0_epc_i;
     logic stallreq_from_if;
     logic stallreq_from_id;
     logic stallreq_from_ex;
     logic stallreq_from_mem;
     wire [31:0] new_pc_ref;
     wire [31:0] new_pc_dut;
     wire flush_ref;
     wire flush_dut;
     wire [5:0] stall_ref;
     wire [5:0] stall_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (new_pc_ref === new_pc_dut) && (flush_ref === flush_dut) && (stall_ref === stall_dut);
    stimulus_gen stim1 (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem)
    );

    RefModule good1 (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref)
    );

    TopModule top_module1 (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut)
    );

    always @(rst or excepttype_i or cp0_epc_i or stallreq_from_if or stallreq_from_id or stallreq_from_ex or stallreq_from_mem) begin
        #1;
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
