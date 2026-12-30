`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic [1:0] wave_choice;
    wire [4:0] wave_ref;
    wire [4:0] wave_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (wave_ref !== wave_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1; wave_choice=0;
    repeat (60) begin @(posedge clk); #1 check(); end
    wave_choice=1; repeat (40) begin @(posedge clk); #1 check(); end
    wave_choice=2; repeat (50) begin @(posedge clk); #1 check(); end
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
