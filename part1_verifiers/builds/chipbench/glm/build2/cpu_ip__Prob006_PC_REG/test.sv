`timescale 1ns/1ns
module tb;
    reg clk = 0;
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

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (pc_ref !== pc_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (ce_ref !== ce_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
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

    TopModule dut_i (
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

    initial begin
rst = 1; flush=0; stall=0; new_pc=0; branch_flag_i=0; branch_target_address_i=0;
    repeat (4) @(posedge clk);
    #1 check();
    rst = 0;
    repeat (2000) begin
        @(negedge clk); #1;
        rst = $urandom & 1; stall = $urandom; flush = $urandom & 1; new_pc = $urandom;
        branch_flag_i = $urandom & 1; branch_target_address_i = $urandom;
        #1 check(); @(posedge clk); #1 check();
    end
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
