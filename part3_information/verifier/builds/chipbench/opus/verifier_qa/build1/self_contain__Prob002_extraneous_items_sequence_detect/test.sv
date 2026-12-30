`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_match = 0;
    int errortime_match = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic a;
    logic match_ref;
    logic match_dut;

    task automatic bits(input logic [15:0] v, input int n);   // send v[n-1] first
        for (int i = n - 1; i >= 0; i--) @(posedge clk) a <= v[i];
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut) );

    wire tb_match = (match_ref === (match_ref ^ match_dut ^ match_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(match_ref === (match_ref ^ match_dut ^ match_ref))) begin
            if (errors_match == 0) errortime_match = $time;
            errors_match++;
        end
    end

    initial begin
        rst_n <= 1'b0; a <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        bits(16'b011000110, 9);
        bits(16'b011111110, 9);
        bits(16'b011101110, 9);
        bits(16'b011010110, 9);
        bits(16'b111000110, 9);
        bits(16'b011000111, 9);
        bits(16'b0110110110, 10);
        repeat (400) begin
            case ($urandom % 4)
                0: bits({7'b0, 3'b011, 3'($urandom), 3'b110}, 9);
                1: bits({7'b0, 3'b011, 3'($urandom), 3'b110} ^ (16'b1 << ($urandom % 9)), 9);
                2: bits(16'($urandom), 1 + $urandom % 9);
                default: bits(16'b110, 3);
            endcase
        end
        bits(16'b0110101, 7);
        #3 rst_n = 1'b0;
        bits(16'b10, 2);
        #3 rst_n = 1'b1;
        repeat (100) bits(($urandom % 2) ? {7'b0, 3'b011, 3'($urandom), 3'b110} : 16'($urandom), 9);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
