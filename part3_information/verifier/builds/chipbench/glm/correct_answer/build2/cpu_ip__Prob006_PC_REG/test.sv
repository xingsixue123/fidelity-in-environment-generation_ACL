`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg clk;
    reg rst;
    logic [6-1:0] stall;
    logic flush;
    logic [32-1:0] new_pc;
    logic branch_flag_i;
    logic [32-1:0] branch_target_address_i;
    logic [32-1:0] pc_ref, pc_dut;
    logic ce_ref, ce_dut;
    initial begin clk = 1'b0; forever #5 clk = ~clk; end

    task drive_inputs;
        begin
            stall = $urandom;
            flush = $urandom & 1'b1;
            new_pc = $urandom;
            branch_flag_i = $urandom & 1'b1;
            branch_target_address_i = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({pc_ref, ce_ref}) !== ({pc_dut, ce_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk or negedge clk) take_sample;



    RefModule reference (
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

    TopModule candidate (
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
        errors = 0;
        samples = 0;
    iteration = 0;
        stall = '0;
        flush = 1'b0;
        new_pc = '0;
        branch_flag_i = 1'b0;
        branch_target_address_i = '0;
        rst = 1'b1;
        repeat (5) @(posedge clk);
        rst = 1'b0;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                rst = 1'b1;
            end else begin
                rst = 1'b0;
            end
            @(negedge clk);
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

