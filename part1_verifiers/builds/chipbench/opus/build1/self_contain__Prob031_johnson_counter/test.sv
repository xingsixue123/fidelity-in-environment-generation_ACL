`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire  [3:0] Q_ref;
    wire  [3:0] Q_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_Q = 0, errt_Q = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (Q_ref !== (Q_ref ^ Q_dut ^ Q_ref)) begin   // reference X bits = don't care
                if (err_Q == 0) errt_Q = $time;
                err_Q = err_Q + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (30) @(negedge clk);
        for (k = 0; k < 8; k = k + 1) begin tb_reset_pulse(1 + $urandom % 2); repeat (3 + $urandom % 12) @(negedge clk); end
        repeat (10) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_Q) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", err_Q, errt_Q);
        else $display("Hint: Output '%s' has no mismatches.", "Q");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
