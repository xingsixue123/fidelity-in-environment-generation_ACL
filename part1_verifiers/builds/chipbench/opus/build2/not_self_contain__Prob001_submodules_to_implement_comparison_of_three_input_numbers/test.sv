`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_d = 0; int tb_errtime_d = 0; bit tb_en_d = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    wire  [7:0] d_ref;
    wire  [7:0] d_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_d && $isunknown(d_ref)) tb_refx++;
        if (tb_en_d && (d_ref !== (d_ref ^ d_dut ^ d_ref))) begin
            if (tb_err_d == 0) tb_errtime_d = $time;
            tb_err_d++;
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
        rst_n = 1; a = 8'd5; b = 8'd6; c = 8'd7;
        #1 rst_n = 0;
        tb_chk = 1;
        // inputs keep changing during reset
        repeat (3) @(posedge clk) begin a <= $urandom; b <= $urandom; c <= $urandom; end
        #2 rst_n = 1;          // release in the middle of a cycle
        repeat (20) @(posedge clk) begin a <= $urandom; b <= $urandom; c <= $urandom; end
        // ties and extremes
        repeat (40) @(posedge clk) begin
            case ($urandom_range(0,5))
                0: begin a <= 0; b <= $urandom; c <= $urandom; end
                1: begin a <= 8'hFF; b <= 8'hFF; c <= 8'hFF; end
                2: begin a <= 8'h80; b <= 8'h7F; c <= 8'h81; end    // unsigned comparison
                3: begin a <= $urandom; b <= a; c <= a; end
                4: begin a <= 8'hFE; b <= 8'hFF; c <= 8'h01; end
                default: begin a <= $urandom; b <= $urandom; c <= $urandom; end
            endcase
        end
        repeat (2000) begin
            @(posedge clk) begin a <= $urandom; b <= $urandom; c <= $urandom; end
            // asynchronous reset pulses in the middle of a cycle
            if ($urandom_range(0,99) == 0) begin
                #3 rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) begin a <= $urandom; b <= $urandom; c <= $urandom; end
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (4) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", tb_err_d, tb_errtime_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
