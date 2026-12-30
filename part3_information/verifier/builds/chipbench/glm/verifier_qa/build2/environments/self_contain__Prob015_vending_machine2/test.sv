`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst = 0;
    reg  d1 = 0;
    reg  d2 = 0;
    reg  sel = 0;
        wire  ref_out1;
    wire  dut_out1;
    wire  ref_out2;
    wire  dut_out2;
    wire  ref_out3;
    wire  dut_out3;

        RefModule ref_i (
            .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(ref_out1),
        .out2(ref_out2),
        .out3(ref_out3)
        );

        TopModule dut_i (
            .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(dut_out1),
        .out2(dut_out2),
        .out3(dut_out3)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_out1 === 1'bx) && ref_out1 !== dut_out1) stats_errors = stats_errors + 1;
        if (!(ref_out2 === 1'bx) && ref_out2 !== dut_out2) stats_errors = stats_errors + 1;
        if (!(ref_out3 === 1'bx) && ref_out3 !== dut_out3) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst=0; d1=0; d2=0; sel=0;
    repeat (4) @(posedge clk);
    #2 rst=1;
    #10 d1=1; #10 d1=0; #10 d1=1; #10 d1=0; #10 d1=1; #10 d1=0; #10 d1=1;
    #10 begin d1=0; sel=1; d2=1; end
    #10 d2=0; #10 d2=1; #10 d2=0; #10 d2=1; #10 d2=0;
    repeat (200) begin #10 begin d1=$urandom; d2=$urandom; sel=$urandom; end end
    #2 rst=0; #20; #2 rst=1;
    repeat (200) begin #10 begin d1=$urandom; d2=$urandom; sel=$urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
