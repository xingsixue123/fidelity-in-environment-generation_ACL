`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst = 0;
    reg [5:0] stall = 0;
    reg  flush = 0;
    reg [31:0] new_pc = 0;
    reg  branch_flag_i = 0;
    reg [31:0] branch_target_address_i = 0;
        wire [31:0] ref_pc;
    wire [31:0] dut_pc;
    wire  ref_ce;
    wire  dut_ce;

        RefModule ref_i (
            .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(ref_pc),
        .ce(ref_ce)
        );

        TopModule dut_i (
            .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(dut_pc),
        .ce(dut_ce)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_pc === 32'hx) && ref_pc !== dut_pc) stats_errors = stats_errors + 1;
        if (!(ref_ce === 1'bx) && ref_ce !== dut_ce) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
    repeat (4) @(posedge clk);
    #2 rst = 0;
    repeat (300) begin
        #10 begin
            stall = $urandom;
            flush = $urandom;
            new_pc = $urandom;
            branch_flag_i = $urandom;
            branch_target_address_i = $urandom;
        end
    end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
