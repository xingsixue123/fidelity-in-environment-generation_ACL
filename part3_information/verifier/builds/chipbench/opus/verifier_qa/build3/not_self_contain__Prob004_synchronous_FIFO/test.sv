`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic       rst_n,
    output logic       winc,
    output logic       rinc,
    output logic [7:0] wdata
);
    task automatic traffic(input int n, input int pw, input int pr);
        repeat (n) begin
            @(posedge clk);
            winc  <= ($urandom % 100 < pw);
            rinc  <= ($urandom % 100 < pr);
            wdata <= $urandom;
        end
    endtask

    initial begin
        rst_n <= 1'b0; winc <= 1'b0; rinc <= 1'b0; wdata <= 8'd0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        traffic(2, 0, 0);
        traffic(40, 100, 0);      // fill every instance past full
        traffic(6, 100, 100);     // write while full (+ read)
        traffic(3, 100, 0);
        traffic(40, 0, 100);      // drain past empty
        traffic(4, 100, 100);     // read while empty (+ write)
        traffic(3, 0, 100);
        traffic(300, 50, 50);
        traffic(200, 80, 30);
        traffic(200, 30, 80);
        traffic(200, 90, 60);
        traffic(5, 100, 0);
        // asynchronous reset with data stored (rdata is not cleared)
        #2 rst_n = 1'b0;
        traffic(3, 100, 100);
        #2 rst_n = 1'b1;
        traffic(4, 0, 100);       // reads right after reset are ignored (empty)
        traffic(300, 60, 50);
        traffic(100, 20, 90);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_wfull;
        int errortime_wfull;
        int errors_rempty;
        int errortime_rempty;
        int errors_rdata;
        int errortime_rdata;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic       rst_n;
    logic       winc;
    logic       rinc;
    logic [7:0] wdata;

    // instance 1: design defaults (graded as WIDTH=8, DEPTH=16)
    logic       wfull1_ref, rempty1_ref, wfull1_dut, rempty1_dut;
    logic [7:0] rdata1_ref, rdata1_dut;
    // instance 2: WIDTH=8, DEPTH=4
    logic       wfull2_ref, rempty2_ref, wfull2_dut, rempty2_dut;
    logic [7:0] rdata2_ref, rdata2_dut;
    // instance 3: WIDTH=8, DEPTH=32
    logic       wfull3_ref, rempty3_ref, wfull3_dut, rempty3_dut;
    logic [7:0] rdata3_ref, rdata3_dut;

    wire match_wfull  = ({wfull1_ref, wfull2_ref, wfull3_ref} ===
                         ({wfull1_ref, wfull2_ref, wfull3_ref} ^ {wfull1_dut, wfull2_dut, wfull3_dut} ^ {wfull1_ref, wfull2_ref, wfull3_ref}));
    wire match_rempty = ({rempty1_ref, rempty2_ref, rempty3_ref} ===
                         ({rempty1_ref, rempty2_ref, rempty3_ref} ^ {rempty1_dut, rempty2_dut, rempty3_dut} ^ {rempty1_ref, rempty2_ref, rempty3_ref}));
    wire match_rdata  = ({rdata1_ref, rdata2_ref, rdata3_ref} ===
                         ({rdata1_ref, rdata2_ref, rdata3_ref} ^ {rdata1_dut, rdata2_dut, rdata3_dut} ^ {rdata1_ref, rdata2_ref, rdata3_ref}));
    wire tb_match = match_wfull & match_rempty & match_rdata;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk,
        .rst_n,
        .winc,
        .rinc,
        .wdata );

    RefModule good1 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull1_ref), .rempty(rempty1_ref), .rdata(rdata1_ref) );
    RefModule #(.WIDTH(8), .DEPTH(4)) good2 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull2_ref), .rempty(rempty2_ref), .rdata(rdata2_ref) );
    RefModule #(.WIDTH(8), .DEPTH(32)) good3 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull3_ref), .rempty(rempty3_ref), .rdata(rdata3_ref) );

    TopModule top_module1 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull1_dut), .rempty(rempty1_dut), .rdata(rdata1_dut) );
    TopModule #(.WIDTH(8), .DEPTH(4)) top_module2 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull2_dut), .rempty(rempty2_dut), .rdata(rdata2_dut) );
    TopModule #(.WIDTH(8), .DEPTH(32)) top_module3 (
        .clk, .rst_n, .winc, .rinc, .wdata,
        .wfull(wfull3_dut), .rempty(rempty3_dut), .rdata(rdata3_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_wfull) begin
            if (stats1.errors_wfull == 0) stats1.errortime_wfull = $time;
            stats1.errors_wfull = stats1.errors_wfull + 1'b1;
        end
        if (!match_rempty) begin
            if (stats1.errors_rempty == 0) stats1.errortime_rempty = $time;
            stats1.errors_rempty = stats1.errors_rempty + 1'b1;
        end
        if (!match_rdata) begin
            if (stats1.errors_rdata == 0) stats1.errortime_rdata = $time;
            stats1.errors_rdata = stats1.errors_rdata + 1'b1;
        end
    end

    final begin
        if (stats1.errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", stats1.errors_wfull, stats1.errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (stats1.errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", stats1.errors_rempty, stats1.errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (stats1.errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", stats1.errors_rdata, stats1.errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
