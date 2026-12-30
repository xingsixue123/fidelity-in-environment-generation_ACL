`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic [5:0] stall;
    logic flush, branch_flag_i;
    logic [31:0] new_pc, branch_target_address_i;
    logic [32:0] refv, dutv;
    integer errors = 0, samples = 0;

    assign refv = {refpc, refce};
    assign dutv = {dutpc, dutce};
    logic [31:0] refpc, dutpc;
    logic refce, dutce;

    RefModule r(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                .pc(refpc), .ce(refce));
    TopModule d(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                .pc(dutpc), .ce(dutce));

    reg check_enable = 1'b0;
    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refce === (refce ^ dutce ^ refce))) errors = errors + 1;
        if (check_enable && !(refpc === (refpc ^ dutpc ^ refpc))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst = 0;
        @(posedge clk);
        @(negedge clk); check_enable = 1'b1;
        repeat (10) begin
            @(posedge clk);
            stall <= $urandom; flush <= 0; branch_flag_i <= 0;
            new_pc <= $urandom; branch_target_address_i <= $urandom;
        end
        repeat (700) begin
            @(posedge clk);
            stall <= $urandom;
            flush <= (($urandom & 7) == 0);
            branch_flag_i <= ($urandom & 1);
            new_pc <= $urandom;
            branch_target_address_i <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
