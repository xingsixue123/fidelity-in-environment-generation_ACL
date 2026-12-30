`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst,
    output logic we_i,
    output logic [4:0] waddr_i,
    output logic [4:0] raddr_i,
    output logic [31:0] data_i,
    output logic [31:0] excepttype_i,
    output logic [5:0] int_i,
    output logic [31:0] current_inst_addr_i,
    output logic is_in_delayslot_i,
    input wire [31:0] data_o,
    input wire [31:0] count_o,
    input wire [31:0] compare_o,
    input wire [31:0] status_o,
    input wire [31:0] cause_o,
    input wire [31:0] epc_o,
    input wire [31:0] config_o,
    input wire [31:0] prid_o,
    input wire timer_int_o
);
    initial begin
        rst <= 1; we_i <= 0; waddr_i <= 0; raddr_i <= 0; data_i <= 0; excepttype_i <= 0; int_i <= 0;
        current_inst_addr_i <= 0; is_in_delayslot_i <= 0;
        repeat (3) @(posedge clk); #1 rst <= 0;
        repeat (1200) @(posedge clk) begin
            we_i <= ($urandom & 3) == 0; waddr_i <= $urandom & 31; raddr_i <= $urandom & 31; data_i <= $urandom;
            excepttype_i <= (($urandom & 15) == 0) ? $urandom & 31 : 0; int_i <= $urandom;
            current_inst_addr_i <= $urandom; is_in_delayslot_i <= $urandom & 1;
        end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst;
     logic we_i;
     logic [4:0] waddr_i;
     logic [4:0] raddr_i;
     logic [31:0] data_i;
     logic [31:0] excepttype_i;
     logic [5:0] int_i;
     logic [31:0] current_inst_addr_i;
     logic is_in_delayslot_i;
     wire [31:0] data_o_ref;
     wire [31:0] data_o_dut;
     wire [31:0] count_o_ref;
     wire [31:0] count_o_dut;
     wire [31:0] compare_o_ref;
     wire [31:0] compare_o_dut;
     wire [31:0] status_o_ref;
     wire [31:0] status_o_dut;
     wire [31:0] cause_o_ref;
     wire [31:0] cause_o_dut;
     wire [31:0] epc_o_ref;
     wire [31:0] epc_o_dut;
     wire [31:0] config_o_ref;
     wire [31:0] config_o_dut;
     wire [31:0] prid_o_ref;
     wire [31:0] prid_o_dut;
     wire timer_int_o_ref;
     wire timer_int_o_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (data_o_ref === data_o_dut) && (count_o_ref === count_o_dut) && (compare_o_ref === compare_o_dut) && (status_o_ref === status_o_dut) && (cause_o_ref === cause_o_dut) && (epc_o_ref === epc_o_dut) && (config_o_ref === config_o_dut) && (prid_o_ref === prid_o_dut) && (timer_int_o_ref === timer_int_o_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i)
    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_ref),
        .count_o(count_o_ref),
        .compare_o(compare_o_ref),
        .status_o(status_o_ref),
        .cause_o(cause_o_ref),
        .epc_o(epc_o_ref),
        .config_o(config_o_ref),
        .prid_o(prid_o_ref),
        .timer_int_o(timer_int_o_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut),
        .count_o(count_o_dut),
        .compare_o(compare_o_dut),
        .status_o(status_o_dut),
        .cause_o(cause_o_dut),
        .epc_o(epc_o_dut),
        .config_o(config_o_dut),
        .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut)
    );

    always @(posedge clk, negedge clk, negedge rst) begin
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
