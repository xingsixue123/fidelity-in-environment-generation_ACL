`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic data;
    logic data_valid;
    wire  match_ref;
    wire  match_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_match = 0, errt_match = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_dut) );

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
    // send bits; each valid bit may be preceded by invalid cycles (random data)
    task automatic send(input [31:0] bits, input integer n, input integer gaps);
        integer j;
        for (j = n - 1; j >= 0; j = j - 1) begin
            while (gaps > 0 && ($urandom % 3 == 0)) begin @(negedge clk); data = $urandom; data_valid = 1'b0; end
            @(negedge clk); data = bits[j]; data_valid = 1'b1;
        end
    endtask
    task automatic idle(input integer n);
        repeat (n) begin @(negedge clk); data = $urandom; data_valid = 1'b0; end
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; data = 1'b0; data_valid = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        send(4'b0110, 4, 0); idle(2);
        send(8'b0110_0110, 8, 0); idle(1);                  // back to back
        send(7'b0110110, 7, 0); idle(1);                    // overlapping use of the last 0 is not allowed
        send(5'b01100, 5, 0); send(3'b110, 3, 0); idle(2);  // ...but a new 0 after a detection starts a new one
        send(4'b0110, 4, 1); idle(1);                       // with invalid gaps
        send(4'b0110, 4, 0); idle(1); send(3'b110, 3, 0); idle(2); // invalid cycle after detection restarts
        send(6'b001110, 6, 0); send(6'b010110, 6, 0); send(5'b01110, 5, 0); idle(2);
        for (k = 0; k < 1500; k = k + 1) begin
            case ($urandom % 6)
                0: send(4'b0110, 4, $urandom % 2);
                1: send(3'b011, 3, $urandom % 2);
                2: idle(1 + $urandom % 2);
                default: send($urandom, 1 + $urandom % 3, $urandom % 2);
            endcase
            if (k % 300 == 299) tb_reset_pulse(1 + $urandom % 3);
        end
        send(4'b0110, 4, 0); @(negedge clk); data_valid = 1'b0; @(posedge clk); #2 rst_n = 0; repeat (2) @(negedge clk); rst_n = 1;
        send(4'b0110, 4, 0); idle(3);
        #1 $finish;
    end

    final begin
        if (err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_match, errt_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
