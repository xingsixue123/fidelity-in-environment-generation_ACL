`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_result_o = 0; int tb_errtime_result_o = 0; bit tb_en_result_o = 1;
    int tb_err_ready_o = 0; int tb_errtime_ready_o = 0; bit tb_en_ready_o = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    wire  [63:0] result_o_ref;
    wire  [63:0] result_o_dut;
    wire  ready_o_ref;
    wire  ready_o_dut;


    function automatic logic [31:0] tb_opnd(input bit allow_zero);
        case ($urandom_range(0,11))
            0: return allow_zero ? 32'd0 : 32'd7;
            1: return 32'd1;
            2: return 32'hFFFF_FFFF;
            3: return 32'h8000_0000;
            4: return 32'h7FFF_FFFF;
            5: return $urandom_range(1,20);
            6: return -$urandom_range(1,20);
            7: return $urandom & 32'h0000_FFFF;
            8: return $urandom | 32'h8000_0000;
            default: return $urandom;
        endcase
    endfunction

    // one division. Operands are held from the start request until the result appears.
    // hold: extra edges start_i stays 1 after ready_o rose (operands randomized meanwhile);
    // gap : extra edges with start_i=0 before returning
    task automatic tb_div(input bit s, input logic [31:0] a, input logic [31:0] b, input int hold, input int gap);
        @(posedge clk); signed_div_i <= s; opdata1_i <= a; opdata2_i <= b; start_i <= 1'b1;
        repeat ((b == 0) ? 3 : 35) @(posedge clk);         // now at the edge where ready_o rose
        repeat (hold) @(posedge clk) begin
            opdata1_i <= $urandom; opdata2_i <= $urandom; signed_div_i <= $urandom;
        end
        start_i <= 1'b0;
        opdata1_i <= $urandom; opdata2_i <= $urandom; signed_div_i <= $urandom;
        repeat (gap) @(posedge clk);
    endtask

    // start_i drops exactly for the edge on which the result would appear -> discarded
    task automatic tb_div_drop(input bit s, input logic [31:0] a, input logic [31:0] b, input int gap);
        @(posedge clk); signed_div_i <= s; opdata1_i <= a; opdata2_i <= b; start_i <= 1'b1;
        repeat ((b == 0) ? 2 : 34) @(posedge clk);
        start_i <= 1'b0;
        repeat (1 + gap) @(posedge clk);
    endtask

    // annul_i sampled at the k-th edge after the start edge (1 <= k <= 32), then start_i low
    // for 2+gap edges and a new request is made
    task automatic tb_div_annul(input bit s, input logic [31:0] a, input logic [31:0] b, input int k, input int gap);
        @(posedge clk); signed_div_i <= s; opdata1_i <= a; opdata2_i <= b; start_i <= 1'b1;
        repeat (k) @(posedge clk);
        annul_i <= 1'b1;
        @(posedge clk); annul_i <= 1'b0; start_i <= 1'b0;
        repeat (1 + gap) @(posedge clk);
    endtask

    // signed division where operand signs are flipped (same magnitude) during the computation:
    // the result signs follow the operands present at the edge before ready_o rises
    task automatic tb_div_signflip(input logic [31:0] a, input logic [31:0] b, input int k, input bit f1, input bit f2);
        @(posedge clk); signed_div_i <= 1'b1; opdata1_i <= a; opdata2_i <= b; start_i <= 1'b1;
        repeat (k + 1) @(posedge clk);
        if (f1) opdata1_i <= -a;
        if (f2) opdata2_i <= -b;
        repeat (35 - (k + 1)) @(posedge clk);
        start_i <= 1'b0;
        @(posedge clk);
    endtask


    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_result_o && $isunknown(result_o_ref)) tb_refx++;
        if (tb_en_result_o && (result_o_ref !== (result_o_ref ^ result_o_dut ^ result_o_ref))) begin
            if (tb_err_result_o == 0) tb_errtime_result_o = $time;
            tb_err_result_o++;
            tb_any = 1'b1;
        end
        if (tb_en_ready_o && $isunknown(ready_o_ref)) tb_refx++;
        if (tb_en_ready_o && (ready_o_ref !== (ready_o_ref ^ ready_o_dut ^ ready_o_ref))) begin
            if (tb_err_ready_o == 0) tb_errtime_ready_o = $time;
            tb_err_ready_o++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        rst <= 0;
        repeat (2) @(posedge clk);
        // directed: unsigned / signed, all sign combinations
        tb_div(0, 32'd100, 32'd7, 0, 0);
        tb_div(1, 32'd100, 32'd7, 2, 1);
        tb_div(1, -32'd100, 32'd7, 1, 0);
        tb_div(1, 32'd100, -32'd7, 0, 2);
        tb_div(1, -32'd100, -32'd7, 3, 0);
        tb_div(0, -32'd100, 32'd7, 0, 0);
        tb_div(0, 32'hFFFF_FFFF, 32'd1, 0, 0);
        tb_div(1, 32'h8000_0000, 32'hFFFF_FFFF, 0, 0);
        tb_div(1, 32'h8000_0000, 32'd1, 0, 0);
        tb_div(0, 32'h8000_0000, 32'h8000_0000, 0, 0);
        tb_div(0, 32'd5, 32'd9, 0, 0);
        tb_div(1, -32'd5, 32'd9, 0, 0);
        tb_div(1, 32'd0, -32'd9, 0, 0);
        // divide by zero
        tb_div(0, 32'd1234, 32'd0, 0, 0);
        tb_div(1, -32'd1234, 32'd0, 2, 1);
        // start dropped on the result edge
        tb_div_drop(0, 32'd1000, 32'd3, 0);
        tb_div_drop(1, -32'd1000, 32'd0, 1);
        // annul at various points of the computation
        tb_div_annul(0, 32'd99999, 32'd13, 1, 0);
        tb_div_annul(1, -32'd99999, 32'd13, 17, 1);
        tb_div_annul(0, 32'hFFFF_0000, 32'd3, 32, 0);
        tb_div(0, 32'd77, 32'd5, 0, 0);
        // operand sign changes during the computation
        tb_div_signflip(32'd1000, 32'd7, 5, 1, 0);
        tb_div_signflip(32'd1000, 32'd7, 20, 0, 1);
        tb_div_signflip(-32'd12345, 32'd17, 10, 1, 1);
        tb_div_signflip(32'd5, -32'd3, 30, 1, 0);
        // synchronous reset in the middle of a computation (first reset cycle not checked)
        @(posedge clk); signed_div_i <= 0; opdata1_i <= 32'd500; opdata2_i <= 32'd3; start_i <= 1;
        repeat (10) @(posedge clk);
        rst <= 1; tb_chk <= 0;
        @(posedge clk) tb_chk <= 1;
        @(posedge clk) begin rst <= 0; start_i <= 0; end
        @(posedge clk);
        // reset while the result is being held
        @(posedge clk); signed_div_i <= 0; opdata1_i <= 32'd500; opdata2_i <= 32'd3; start_i <= 1;
        repeat (37) @(posedge clk);
        rst <= 1; tb_chk <= 0;
        @(posedge clk) tb_chk <= 1;
        @(posedge clk) begin rst <= 0; start_i <= 0; end
        @(posedge clk);
        // random transactions
        repeat (220) begin
            int kind; kind = $urandom_range(0,19);
            if (kind < 14)
                tb_div($urandom, tb_opnd(1), tb_opnd(kind == 0), $urandom_range(0,3), $urandom_range(0,2));
            else if (kind < 16)
                tb_div_drop($urandom, tb_opnd(1), tb_opnd(kind == 14), $urandom_range(0,2));
            else if (kind < 18)
                tb_div_annul($urandom, tb_opnd(1), tb_opnd(0), $urandom_range(1,32), $urandom_range(0,3));
            else begin
                logic [31:0] a, b;
                a = tb_opnd(1); b = tb_opnd(0);
                if (a == 32'h8000_0000) a = 32'd3;
                if (b == 32'h8000_0000) b = 32'd5;
                tb_div_signflip(a, b, $urandom_range(1,31), $urandom, $urandom);
            end
        end
        repeat (3) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_result_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", tb_err_result_o, tb_errtime_result_o);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (tb_err_ready_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", tb_err_ready_o, tb_errtime_ready_o);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
