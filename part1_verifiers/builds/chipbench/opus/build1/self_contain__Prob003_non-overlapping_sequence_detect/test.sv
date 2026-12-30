`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic data;
    wire  match_ref;
    wire  match_dut;
    wire  not_match_ref;
    wire  not_match_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_match = 0, errt_match = 0;
    integer err_not_match = 0, errt_not_match = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin   // reference X bits = don't care
                if (err_match == 0) errt_match = $time;
                err_match = err_match + 1;
                bad = 1'b1;
            end
            if (not_match_ref !== (not_match_ref ^ not_match_dut ^ not_match_ref)) begin   // reference X bits = don't care
                if (err_not_match == 0) errt_not_match = $time;
                err_not_match = err_not_match + 1;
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
    task automatic send(input [31:0] bits, input integer n);
        integer j;
        for (j = n - 1; j >= 0; j = j - 1) begin @(negedge clk); data = bits[j]; end
    endtask

    initial begin : stimulus

        integer k, b;
        rst_n = 1'b0; data = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        // groups: match, match, every single-bit deviation position, all-zero, all-one
        send(6'b011100, 6); send(6'b011100, 6);
        for (b = 0; b < 6; b = b + 1) send(6'b011100 ^ (6'b1 << b), 6);
        send(6'b000000, 6); send(6'b111111, 6); send(6'b011100, 6);
        // the sequence straddling a group boundary must not be detected
        send(3'b000, 3); send(6'b011100, 6); send(3'b000, 3);
        for (k = 0; k < 600; k = k + 1) begin
            case ($urandom % 4)
                0, 1: send(6'b011100, 6);
                2: send(6'b011100 ^ (6'b1 << ($urandom % 6)), 6);
                default: send($urandom, 6);
            endcase
            if (k % 150 == 149) begin
                // reset in the middle of a group, then aligned groups again
                send($urandom, 1 + $urandom % 5);
                tb_reset_pulse(1 + $urandom % 3);
            end
        end
        // reset while an output pulse is high
        send(6'b011100, 6); @(negedge clk); data = 0; @(posedge clk); #1 rst_n = 0; repeat (2) @(negedge clk); rst_n = 1;
        send(6'b011100, 6); send(6'b011101, 6); send(0, 2);
        #1 $finish;
    end

    final begin
        if (err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_match, errt_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (err_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", err_not_match, errt_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
