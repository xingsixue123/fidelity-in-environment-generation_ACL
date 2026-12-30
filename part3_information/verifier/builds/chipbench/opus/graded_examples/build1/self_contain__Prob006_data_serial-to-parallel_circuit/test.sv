`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic valid_a,
    output logic data_a
);
    // one cycle with valid_a = v and data_a = d
    task cyc(input bit v, input bit d);
        @(posedge clk) begin valid_a <= v; data_a <= d; end
    endtask

    // a 6-bit word, LSB first, with optional random idle gaps
    task word(input [5:0] w, input int gap_pct);
        for (int i = 0; i < 6; i++) begin
            while (($urandom % 100) < gap_pct) cyc(1'b0, $urandom);
            cyc(1'b1, w[i]);
        end
    endtask

    // short asynchronous reset pulse inside the current cycle (no clock edge while low)
    task pulse();
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
    endtask

    // reset asserted at a clock edge, held over n rising edges, released at an edge
    task reset_cycles(input int n);
        @(posedge clk) begin rst_n <= 1'b0; valid_a <= $urandom; data_a <= $urandom; end
        repeat (n - 1) @(posedge clk) begin valid_a <= $urandom; data_a <= $urandom; end
        @(posedge clk) begin rst_n <= 1'b1; valid_a <= 1'b1; data_a <= $urandom; end
    endtask

    initial begin
        // power-up reset with valid data presented during and right after reset
        rst_n <= 1'b0; valid_a <= 1'b1; data_a <= 1'b1;
        @(posedge clk) begin valid_a <= 1'b1; data_a <= 1'b1; end
        @(posedge clk) begin rst_n <= 1'b1; valid_a <= 1'b1; data_a <= 1'b1; end   // not received (ready_a = 0)
        // back-to-back words at full speed
        word(6'b000001, 0); word(6'b100000, 0); word(6'b101101, 0); word(6'b010010, 0);
        word(6'b111111, 0); word(6'b000000, 0); word(6'b110100, 0);
        // idle cycles, data toggling while not valid
        repeat (4) cyc(1'b0, $urandom);
        // words with gaps between bits
        word(6'b011001, 50); word(6'b100110, 50); word(6'b111000, 30);
        repeat (3) cyc(1'b0, 1'b1);
        // all 64 words with random gaps
        for (int w = 0; w < 64; w++) word(w[5:0], 25);

        // reset in the middle of a word (held over edges): partial word discarded
        word(6'b101010, 0);
        cyc(1'b1, 1'b1); cyc(1'b1, 1'b0); cyc(1'b1, 1'b1);
        reset_cycles(2);
        word(6'b110011, 0); word(6'b001100, 0);
        // reset asserted right when valid_b is high
        word(6'b111011, 0);
        @(posedge clk) begin rst_n <= 1'b0; valid_a <= 1'b1; data_a <= 1'b0; end
        @(posedge clk) begin rst_n <= 1'b1; valid_a <= 1'b1; data_a <= 1'b0; end
        word(6'b010101, 0);
        // short asynchronous pulses: mid-word, and in the valid_b cycle
        cyc(1'b1, 1'b1); cyc(1'b1, 1'b1);
        cyc(1'b1, 1'b0); pulse();          // this bit is presented while ready_a drops
        cyc(1'b1, 1'b1);                   // still not ready (first edge after release raises ready_a)
        word(6'b100011, 0);
        word(6'b011110, 0);
        cyc(1'b1, 1'b0); pulse();
        word(6'b001011, 10);
        cyc(1'b0, 1'b1); pulse();          // pulse in an idle cycle
        cyc(1'b0, 1'b0);
        word(6'b111110, 0);

        // random: mostly valid traffic, occasional resets
        for (int n = 0; n < 3000; n++) begin
            case ($urandom % 64)
                0:       begin cyc(1'b1, $urandom); pulse(); end
                1:       reset_cycles(1 + $urandom % 2);
                2, 3:    word($urandom, 0);
                default: cyc(($urandom % 4) != 0, $urandom);
            endcase
        end
        repeat (8) cyc(1'b1, $urandom);
        cyc(1'b0, 1'b0);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_ready_a;
        int errortime_ready_a;
        int errors_valid_b;
        int errortime_valid_b;
        int errors_data_b;
        int errortime_data_b;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, valid_a, data_a;
    logic       ready_a_ref, ready_a_dut, valid_b_ref, valid_b_dut;
    logic [5:0] data_b_ref, data_b_dut;

    stimulus_gen stim1 (.clk, .rst_n, .valid_a, .data_a);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                           .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { ready_a_ref, valid_b_ref, data_b_ref } ===
                      ( { ready_a_ref, valid_b_ref, data_b_ref } ^ { ready_a_dut, valid_b_dut, data_b_dut } ^ { ready_a_ref, valid_b_ref, data_b_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin
            if (stats1.errors_ready_a == 0) stats1.errortime_ready_a = $time;
            stats1.errors_ready_a++;
        end
        if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin
            if (stats1.errors_valid_b == 0) stats1.errortime_valid_b = $time;
            stats1.errors_valid_b++;
        end
        if (data_b_ref !== (data_b_ref ^ data_b_dut ^ data_b_ref)) begin
            if (stats1.errors_data_b == 0) stats1.errortime_data_b = $time;
            stats1.errors_data_b++;
        end
        #1;
    end

    final begin
        if (stats1.errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", stats1.errors_ready_a, stats1.errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (stats1.errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", stats1.errors_valid_b, stats1.errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (stats1.errors_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", stats1.errors_data_b, stats1.errortime_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
