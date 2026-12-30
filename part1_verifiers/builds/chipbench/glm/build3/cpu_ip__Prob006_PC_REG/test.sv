`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst,
    output logic [5:0] stall,
    output logic flush,
    output logic [31:0] new_pc,
    output logic branch_flag_i,
    output logic [31:0] branch_target_address_i
);
    initial begin
        stall = 6'b0;
        flush = 1'b0;
        new_pc = 32'b0;
        branch_flag_i = 1'b0;
        branch_target_address_i = 32'b0;
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (400) begin
            @(posedge clk);
            stall = $urandom_range(0, 63);
            flush = $urandom_range(0, 1);
            new_pc = $urandom();
            branch_flag_i = $urandom_range(0, 1);
            branch_target_address_i = $urandom();
        end
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (50) begin
            @(posedge clk);
            stall = $urandom_range(0, 63);
            flush = $urandom_range(0, 1);
            new_pc = $urandom();
            branch_flag_i = $urandom_range(0, 1);
            branch_target_address_i = $urandom();
        end
        #1 $finish;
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
    logic [31:0] pc;
    logic ce;
    logic [31:0] pc_ref;
    logic ce_ref;
    logic [31:0] pc_dut;
    logic ce_dut;


    stimulus_gen stim1 (
        .clk,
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

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(pc_ref === pc_dut && ce_ref === ce_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
