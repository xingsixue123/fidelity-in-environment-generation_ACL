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
    logic data;
    logic data_valid;
    logic match_ref;
    logic match_dut;

    int pinv = 0;    // percent of invalid cycles inserted between valid bits
    task automatic vbit(input logic b);
        while (($urandom % 100) < pinv) @(posedge clk) begin data <= $urandom; data_valid <= 1'b0; end
        @(posedge clk) begin data <= b; data_valid <= 1'b1; end
    endtask
    task automatic vbits(input logic [15:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) vbit(v[i]);
    endtask
    task automatic inv();
        @(posedge clk) begin data <= $urandom; data_valid <= 1'b0; end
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
        rst_n <= 1'b0; data <= 1'b0; data_valid <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        vbits(16'b0110, 4); inv();
        vbits(16'b0110, 4); vbits(16'b110, 3);          // valid 0 in the match cycle starts the next sequence
        vbits(16'b0110, 4); vbits(16'b0110, 4);         // valid 1 in the match cycle
        vbits(16'b0110, 4); inv(); vbits(16'b110, 3);   // invalid cycle in the match cycle restarts
        vbits(16'b010110, 6);
        vbits(16'b00110, 5);
        vbits(16'b01110, 5);
        vbits(16'b0110110, 7);
        pinv = 30;
        repeat (60) vbits(16'b0110, 4);
        repeat (300) begin
            pinv = $urandom % 60;
            case ($urandom % 4)
                0: vbits(16'b0110, 4);
                1: vbits(16'b110, 3);
                2: vbits(16'($urandom), 1 + $urandom % 6);
                default: inv();
            endcase
        end
        pinv = 0;
        vbits(16'b011, 3);
        #3 rst_n = 1'b0;
        vbits(16'b0, 1);
        #3 rst_n = 1'b1;
        vbits(16'b0110, 4);
        repeat (300) begin
            pinv = $urandom % 40;
            vbits(($urandom % 2) ? 16'b0110 : 16'($urandom), 4);
        end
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
