`timescale 1ps/1ps

module tb;
    logic clk;
    logic [1:0] sel;
    logic [7:0] d0, d1, d2, d3;
    logic [7:0] ref_y, dut_y;
    int errors, samples;
    bit strobe;
    bit finish_flag;

    initial begin clk=0; forever #5 clk=~clk; end

    task automatic wait_for_end_of_timestep;
        repeat (5) begin
            strobe <= !strobe;
            @(strobe);
        end
    endtask

    task automatic compare;
        if (ref_y !== dut_y) begin
            if (errors == 0) $display("First mismatch sel=%0d d=%h ref=%h dut=%h", sel, {d0,d1,d2,d3}, ref_y, dut_y);
            errors++;
        end
        samples++;
    endtask

    initial begin
        forever begin
            wait_for_end_of_timestep;
            compare;
            if (finish_flag) $finish;
            #1;
        end
    end

    initial begin
        sel = 0; d0 = 0; d1 = 0; d2 = 0; d3 = 0;
        repeat (20) begin
            @(posedge clk);
            sel <= $urandom_range(0,3);
            {d0,d1,d2,d3} <= {$urandom,$urandom};
        end
        #3 finish_flag = 1;
    end

    RefModule ref_i(.sel,.d0,.d1,.d2,.d3,.y(ref_y));
    TopModule dut_i(.sel,.d0,.d1,.d2,.d3,.y(dut_y));

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
