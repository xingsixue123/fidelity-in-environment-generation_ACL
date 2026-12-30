`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc;
    logic branch_flag_i;
    logic [31:0] branch_target_address_i;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [31:0] ref_pc;
    wire [31:0] cand_pc;
    wire  ref_ce;
    wire  cand_ce;

    RefModule reference (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(ref_pc),
        .ce(ref_ce)
    );

    TopModule candidate (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(cand_pc),
        .ce(cand_ce)
    );

    initial rst = 1'b1;
    initial stall = '0;
    initial flush = '0;
    initial new_pc = '0;
    initial branch_flag_i = '0;
    initial branch_target_address_i = '0;

    task automatic randomize_inputs(input integer step);
        begin
            stall = $urandom % (2 ** (5 + 1));
            flush = $urandom & 1;
            new_pc = $urandom % (2 ** (31 + 1));
            branch_flag_i = $urandom & 1;
            branch_target_address_i = $urandom % (2 ** (31 + 1));
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_pc !== cand_pc || ref_ce !== cand_ce) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst = 1'b0;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst = 1'b1;
            if (cycle % 97 == 0 && cycle != 0) rst = 1'b0;
            #(10 - 2);
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
