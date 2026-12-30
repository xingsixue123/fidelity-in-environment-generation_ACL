`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg [9:0] money = 0;
    reg  set = 0;
    reg  boost = 0;
        wire [9:0] ref_remain;
    wire [9:0] dut_remain;
    wire  ref_yellow;
    wire  dut_yellow;
    wire  ref_red;
    wire  dut_red;

        RefModule ref_i (
            .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(ref_remain),
        .yellow(ref_yellow),
        .red(ref_red)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(dut_remain),
        .yellow(dut_yellow),
        .red(dut_red)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_remain === 10'hx) && ref_remain !== dut_remain) stats_errors = stats_errors + 1;
        if (!(ref_yellow === 1'bx) && ref_yellow !== dut_yellow) stats_errors = stats_errors + 1;
        if (!(ref_red === 1'bx) && ref_red !== dut_red) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; money=0; set=0; boost=0;
    repeat (4) @(posedge clk);
    #2 begin rst_n=1; set=1; money=10'd900; end
    #10 set=0;
    repeat (300) begin #10 begin money=$urandom; set=$urandom; boost=$urandom; end end
    #2 rst_n=0;
    repeat (5) @(posedge clk);
    #2 begin rst_n=1; set=1; money=10'd700; end
    #10 set=0;
    repeat (300) begin #10 begin money=$urandom; set=$urandom; boost=$urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
