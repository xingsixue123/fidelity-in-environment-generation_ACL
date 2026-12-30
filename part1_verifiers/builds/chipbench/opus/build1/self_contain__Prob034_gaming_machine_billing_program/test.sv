`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    wire  [9:0] remain_ref;
    wire  [9:0] remain_dut;
    wire  yellow_ref;
    wire  yellow_dut;
    wire  red_ref;
    wire  red_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_remain = 0, errt_remain = 0;
    integer err_yellow = 0, errt_yellow = 0;
    integer err_red = 0, errt_red = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (remain_ref !== (remain_ref ^ remain_dut ^ remain_ref)) begin   // reference X bits = don't care
                if (err_remain == 0) errt_remain = $time;
                err_remain = err_remain + 1;
                bad = 1'b1;
            end
            if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin   // reference X bits = don't care
                if (err_yellow == 0) errt_yellow = $time;
                err_yellow = err_yellow + 1;
                bad = 1'b1;
            end
            if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin   // reference X bits = don't care
                if (err_red == 0) errt_red = $time;
                err_red = err_red + 1;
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
        rst_n = 1'b0; money = 0; set = 0; boost = 0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (3) @(negedge clk);                                   // remain 0: red, holds at 0
        @(negedge clk); set = 1; money = 10'd12; @(negedge clk); set = 0; money = $urandom;
        repeat (16) @(negedge clk);                                  // 12 -> 0 normal mode, yellow below 10
        @(negedge clk); set = 1; money = 10'd13; @(negedge clk); set = 0; boost = 1;
        repeat (10) @(negedge clk);                                  // boost: 13 -> 1, then holds at 1
        boost = 0; repeat (3) @(negedge clk);
        @(negedge clk); set = 1; money = 10'd1; boost = 1; @(negedge clk); set = 0; repeat (3) @(negedge clk);
        @(negedge clk); set = 1; money = 10'd300; @(negedge clk); set = 1; money = 10'd200; @(negedge clk); set = 0;
        for (k = 0; k < 4000; k = k + 1) begin
            @(negedge clk);
            boost = ((k / 300) % 3 == 0) ? 1'b1 : ((k / 300) % 3 == 1) ? 1'b0 : $urandom;
            set = (remain_ref < 10'd600) && ($urandom % 30 == 0);
            money = (($urandom % 4) == 0) ? ($urandom % 400) : ($urandom % 20);
            if (k % 800 == 799) tb_reset_pulse(1 + $urandom % 2);
        end
        @(negedge clk); set = 0; repeat (5) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", err_remain, errt_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", err_yellow, errt_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", err_red, errt_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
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
