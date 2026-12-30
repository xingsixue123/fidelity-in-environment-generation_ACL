`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    wire  [15:0] lcm_out_ref;
    wire  [15:0] lcm_out_dut;
    wire  [7:0] mcd_out_ref;
    wire  [7:0] mcd_out_dut;
    wire  vld_out_ref;
    wire  vld_out_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_lcm_out = 0, errt_lcm_out = 0;
    integer err_mcd_out = 0, errt_mcd_out = 0;
    integer err_vld_out = 0, errt_vld_out = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (lcm_out_ref !== (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref)) begin   // reference X bits = don't care
                if (err_lcm_out == 0) errt_lcm_out = $time;
                err_lcm_out = err_lcm_out + 1;
                bad = 1'b1;
            end
            if (mcd_out_ref !== (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref)) begin   // reference X bits = don't care
                if (err_mcd_out == 0) errt_mcd_out = $time;
                err_mcd_out = err_mcd_out + 1;
                bad = 1'b1;
            end
            if (vld_out_ref !== (vld_out_ref ^ vld_out_dut ^ vld_out_ref)) begin   // reference X bits = don't care
                if (err_vld_out == 0) errt_vld_out = $time;
                err_vld_out = err_vld_out + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    // one transaction: vld_in pulse for one cycle (only when both models are idle), then wait for the
    // reference result, the DUT result (bounded) and a few idle cycles
    integer tb_wait;
    task automatic txn(input [7:0] x, input [7:0] y);
        @(negedge clk); A = x; B = y; vld_in = 1'b1;
        @(negedge clk); vld_in = 1'b0; A = $urandom; B = $urandom;
        tb_wait = 0;
        while (vld_out_ref !== 1'b1 && tb_wait < 2000) begin @(negedge clk); tb_wait = tb_wait + 1; end
        repeat (2 + $urandom % 3) @(negedge clk);
        tb_wait = 0;
        while (vld_out_dut === 1'b1 && tb_wait < 2000) begin @(negedge clk); tb_wait = tb_wait + 1; end
    endtask
    task automatic tb_reset_pulse(input integer ncyc);
        @(negedge clk); rst_n = 1'b0; chk_en = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1; chk_en = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        reg [7:0] x, y;
        chk_en = 1'b0; rst_n = 1'b0; vld_in = 1'b0; A = 0; B = 0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1; chk_en = 1'b1;
        repeat (3) @(negedge clk);
        txn(8'd12, 8'd18); txn(8'd7, 8'd7); txn(8'd1, 8'd1); txn(8'd255, 8'd1); txn(8'd1, 8'd255);
        txn(8'd255, 8'd255); txn(8'd128, 8'd96); txn(8'd17, 8'd13); txn(8'd250, 8'd200); txn(8'd2, 8'd254);
        txn(8'd6, 8'd4); txn(8'd4, 8'd6); txn(8'd255, 8'd254); txn(8'd144, 8'd12);
        for (k = 0; k < 300; k = k + 1) begin
            x = 1 + $urandom % 255; y = 1 + $urandom % 255;
            case ($urandom % 4)
                0: y = x;
                1: y = x * (1 + $urandom % 4);
                default: ;
            endcase
            if (y == 0) y = 1;
            txn(x, y);
            if (k % 100 == 50) tb_reset_pulse(2);
        end
        // reset in the middle of a computation
        @(negedge clk); A = 200; B = 3; vld_in = 1; @(negedge clk); vld_in = 0; repeat (10) @(negedge clk);
        tb_reset_pulse(2); repeat (2) @(negedge clk);
        txn(8'd9, 8'd6);
        repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", err_lcm_out, errt_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (err_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", err_mcd_out, errt_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (err_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", err_vld_out, errt_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
