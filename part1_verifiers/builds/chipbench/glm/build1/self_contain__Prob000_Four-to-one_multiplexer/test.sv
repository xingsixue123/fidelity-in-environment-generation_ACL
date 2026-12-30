`timescale 1ns/1ns

module tb;
    timeunit 1ns;
    timeprecision 1ns;
    integer stats_errors = 0;
    integer stats_samples = 0;
    integer stats_errors_clk = 0;
    integer stats_first_time = 0;

    bit clk_rise = 0;
    bit clk_fall = 0;
    bit strobe = 0;
    int timeout_cycles = 100000;

    initial begin
        $dumpfile("wave.vcd");
        $dumpvars(0, tb);
    end

    task automatic wait_for_end_of_timestep;
        repeat (6) begin
            strobe <= !strobe;
            @(strobe);
        end
    endtask

    task automatic note_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic note_clk_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic finish_check;
        begin
            $display("Simulation finished at %0t", $time);
            $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
            $finish;
        end
    endtask

    initial begin
        #(timeout_cycles * 10);
        $display("TIMEOUT");
        $finish;
    end


    logic [1:0] d0, d1, d2, d3, sel, out_ref, out_dut;
    RefModule ref_i(.*, .mux_out(out_ref));
    TopModule dut_i(.*, .mux_out(out_dut));
    initial begin
        for (int s = 0; s < 4; s++) begin
            sel = s[1:0];
            d0 = (s == 0) ? 2'b11 : $urandom_range(0,3);
            d1 = (s == 1) ? 2'b10 : $urandom_range(0,3);
            d2 = (s == 2) ? 2'b01 : $urandom_range(0,3);
            d3 = (s == 3) ? 2'b00 : $urandom_range(0,3);
            #1 note_sample(out_dut === out_ref);
        end
        finish_check;
    end
endmodule
