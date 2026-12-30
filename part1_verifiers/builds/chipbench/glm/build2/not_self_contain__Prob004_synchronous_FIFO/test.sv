`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst_n;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    wire wfull_ref;
    wire wfull_dut;
    wire rempty_ref;
    wire rempty_dut;
    wire [7:0] rdata_ref;
    wire [7:0] rdata_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (wfull_ref !== wfull_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (rempty_ref !== rempty_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (rdata_ref !== rdata_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref)
    );

    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut)
    );

    initial begin
rst_n=0; repeat (3) @(posedge clk); #1 check(); rst_n=1;
    repeat (1000) begin
        @(negedge clk); #1; winc=($urandom%3!=0); rinc=($urandom%2==0); wdata=$urandom; #1 check();
        @(posedge clk); #1 check();
    end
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
