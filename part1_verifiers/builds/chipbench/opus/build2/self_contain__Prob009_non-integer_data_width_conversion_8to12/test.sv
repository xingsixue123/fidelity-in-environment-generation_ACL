`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_valid_out = 0; int tb_errtime_valid_out = 0; bit tb_en_valid_out = 1;
    int tb_err_data_out = 0; int tb_errtime_data_out = 0; bit tb_en_data_out = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic valid_in;
    logic [7:0] data_in;
    wire  valid_out_ref;
    wire  valid_out_dut;
    wire  [11:0] data_out_ref;
    wire  [11:0] data_out_dut;


    task automatic tb_phase(input int n, input int pv);
        repeat (n) @(posedge clk) begin valid_in <= ($urandom_range(0,99) < pv); data_in <= $urandom; end
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_valid_out && $isunknown(valid_out_ref)) tb_refx++;
        if (tb_en_valid_out && (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref))) begin
            if (tb_err_valid_out == 0) tb_errtime_valid_out = $time;
            tb_err_valid_out++;
            tb_any = 1'b1;
        end
        if (tb_en_data_out && $isunknown(data_out_ref)) tb_refx++;
        if (tb_en_data_out && (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
            if (tb_err_data_out == 0) tb_errtime_data_out = $time;
            tb_err_data_out++;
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
        rst_n = 1; valid_in = 0; data_in = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (2) @(posedge clk) begin valid_in <= 1; data_in <= $urandom; end
        #2 rst_n = 1;
        tb_phase(30, 100);
        tb_phase(200, 50);
        // reset with one / two bytes of a group pending
        tb_phase(1, 100);
        #2 rst_n = 0;
        #3 rst_n = 1;
        tb_phase(7, 100);
        @(posedge clk) valid_in <= 0;
        #2 rst_n = 0;
        @(posedge clk) begin valid_in <= 1; data_in <= $urandom; end
        #3 rst_n = 1;
        tb_phase(2000, 70);
        for (int i = 0; i < 30; i++) begin
            tb_phase($urandom_range(1,20), $urandom_range(10,100));
            if ($urandom_range(0,2) == 0) begin
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) begin valid_in <= $urandom; data_in <= $urandom; end
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        @(posedge clk) valid_in <= 0;
        repeat (3) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", tb_err_valid_out, tb_errtime_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
        if (tb_err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", tb_err_data_out, tb_errtime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
