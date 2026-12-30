`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [15:0] ref_lcm_out;
    wire [15:0] cand_lcm_out;
    wire [7:0] ref_mcd_out;
    wire [7:0] cand_mcd_out;
    wire  ref_vld_out;
    wire  cand_vld_out;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(ref_lcm_out),
        .mcd_out(ref_mcd_out),
        .vld_out(ref_vld_out)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(cand_lcm_out),
        .mcd_out(cand_mcd_out),
        .vld_out(cand_vld_out)
    );

    initial rst_n = 1'b0;
    initial A = '0;
    initial B = '0;
    initial vld_in = '0;

    task automatic randomize_inputs(input integer step);
        begin
            A = $urandom % (2 ** (7 + 1));
            B = $urandom % (2 ** (7 + 1));
            vld_in = $urandom & 1;
        vld_in = (cycle < 10);
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_lcm_out !== cand_lcm_out || ref_mcd_out !== cand_mcd_out || ref_vld_out !== cand_vld_out) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst_n = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) rst_n = 1'b1;
            #(10 - 2);
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
