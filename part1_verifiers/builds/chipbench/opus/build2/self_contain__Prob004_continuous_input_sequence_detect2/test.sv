`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_match = 0; int tb_errtime_match = 0; bit tb_en_match = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic data;
    logic data_valid;
    wire  match_ref;
    wire  match_dut;


    // send bits (MSB first); p_inv: percent chance to insert an invalid cycle before each bit
    task automatic tb_send(input logic [31:0] bits, input int n, input int p_inv);
        for (int i = n - 1; i >= 0; i--) begin
            while ($urandom_range(0,99) < p_inv) @(posedge clk) begin data <= $urandom; data_valid <= 0; end
            @(posedge clk) begin data <= bits[i]; data_valid <= 1; end
        end
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_match && $isunknown(match_ref)) tb_refx++;
        if (tb_en_match && (match_ref !== (match_ref ^ match_dut ^ match_ref))) begin
            if (tb_err_match == 0) tb_errtime_match = $time;
            tb_err_match++;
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
        rst_n = 1; data = 0; data_valid = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (2) @(posedge clk) begin data <= $urandom; data_valid <= $urandom; end
        #2 rst_n = 1;
        tb_send(4'b0110, 4, 0);
        @(posedge clk) begin data <= 1; data_valid <= 0; end
        tb_send(4'b0110, 4, 0);
        tb_send(4'b0110, 4, 0);                    // back to back
        tb_send(7'b0110110, 7, 0);                 // would be a second match only with overlap
        tb_send(5'b00110, 5, 0);
        tb_send(5'b01110, 5, 0);
        tb_send(6'b010110, 6, 0);
        // invalid cycles inside the sequence are ignored
        tb_send(4'b0110, 4, 50);
        tb_send(4'b0110, 4, 50);
        // data_valid low in the cycle where match is high: restart from scratch
        tb_send(4'b0110, 4, 0);
        @(posedge clk) begin data <= 0; data_valid <= 0; end
        tb_send(3'b110, 3, 0);
        // valid 0 right after a match starts a new sequence
        tb_send(4'b0110, 4, 0);
        tb_send(3'b110, 3, 0);
        tb_send(4'b0110, 4, 0);
        tb_send(4'b1110, 4, 0);
        @(posedge clk) begin data <= 0; data_valid <= 0; end
        // reset (sync or async state reset accepted: rst_n held across an edge) while match is high
        tb_send(4'b0110, 4, 0);
        #2 rst_n = 0;
        @(posedge clk) begin data <= 0; data_valid <= 1; end
        #3 rst_n = 1;
        tb_send(3'b110, 3, 0);
        // reset in the middle of a sequence
        tb_send(2'b01, 2, 0);
        #2 rst_n = 0;
        @(posedge clk) begin data <= 1; data_valid <= 1; end
        @(posedge clk) begin data <= 0; data_valid <= 1; end
        #3 rst_n = 1;
        tb_send(2'b10, 2, 0);
        repeat (500) begin
            if ($urandom_range(0,2) == 0) tb_send(4'b0110, 4, $urandom_range(0,1) ? 0 : 30);
            else tb_send($urandom, $urandom_range(1,6), 25);
            if ($urandom_range(0,59) == 0) begin
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(1,2)) @(posedge clk) begin data <= $urandom; data_valid <= $urandom; end
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (3) @(posedge clk) data_valid <= 0;
        $finish;
    end

    final begin
        if (tb_err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", tb_err_match, tb_errtime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
