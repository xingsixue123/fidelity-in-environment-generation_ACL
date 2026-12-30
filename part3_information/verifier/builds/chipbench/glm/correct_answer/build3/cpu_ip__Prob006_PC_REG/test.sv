`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst,
    output logic [5:0] stall,
    output logic flush,
    output logic [31:0] new_pc,
    output logic branch_flag_i,
    output logic [31:0] branch_target_address_i,
    input wire [31:0] pc,
    input wire ce
);
    initial begin
        rst <= 1; stall <= 0; flush <= 0; new_pc <= 0; branch_flag_i <= 0; branch_target_address_i <= 0;
        @(posedge clk); #1 rst <= 0;
        repeat (1000) @(posedge clk) begin
            rst <= ($urandom & 31) == 0; flush <= ($urandom & 7) == 0;
            branch_flag_i <= ($urandom & 3) == 0; stall <= $urandom;
            new_pc <= $urandom; branch_target_address_i <= $urandom;
        end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst;
     logic [5:0] stall;
     logic flush;
     logic [31:0] new_pc;
     logic branch_flag_i;
     logic [31:0] branch_target_address_i;
     wire [31:0] pc_ref;
     wire [31:0] pc_dut;
     wire ce_ref;
     wire ce_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (pc_ref === pc_dut) && (ce_ref === ce_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i)
    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref),
        .ce(ce_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut),
        .ce(ce_dut)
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
