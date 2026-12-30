`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst;
    wire  clk_out7_ref;
    wire  clk_out7_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_clk_out7 = 0, errt_clk_out7 = 0;

    RefModule  good1 (
        .clk_in(clk),
        .rst(rst),
        .clk_out7(clk_out7_ref) );

    TopModule  top_module1 (
        .clk_in(clk),
        .rst(rst),
        .clk_out7(clk_out7_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (clk_out7_ref !== (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref)) begin   // reference X bits = don't care
                if (err_clk_out7 == 0) errt_clk_out7 = $time;
                err_clk_out7 = err_clk_out7 + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer k;
        chk_en = 1'b0; rst = 1'b0;
        repeat (3) @(posedge clk);
        #3 rst = 1'b1; chk_en = 1'b1;
        repeat (150) @(posedge clk);
        for (k = 0; k < 6; k = k + 1) begin
            #3 rst = 1'b0; chk_en = 1'b0;
            repeat (2 + $urandom % 3) @(posedge clk);
            #3 rst = 1'b1; chk_en = 1'b1;
            repeat (20 + $urandom % 40) @(posedge clk);
        end
        repeat (30) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (err_clk_out7) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", err_clk_out7, errt_clk_out7);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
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
