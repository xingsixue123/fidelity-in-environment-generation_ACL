`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    wire reg [9:0] remain_ref;
    wire reg [9:0] remain_dut;
    wire reg yellow_ref;
    wire reg yellow_dut;
    wire reg red_ref;
    wire reg red_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (remain_ref !== remain_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (yellow_ref !== yellow_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (red_ref !== red_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (1500) begin
        @(negedge clk); #1; money=$urandom; set=$urandom&1; boost=$urandom&1; #1 check();
        @(posedge clk); #1 check();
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
