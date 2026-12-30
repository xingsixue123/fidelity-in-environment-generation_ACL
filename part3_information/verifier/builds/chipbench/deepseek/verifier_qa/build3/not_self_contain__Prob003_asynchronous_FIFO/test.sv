`timescale 1ns/1ps

module tb;
    reg wclk = 0, rclk = 0;
    always #5 wclk = ~wclk;
    always #7 rclk = ~rclk;

    reg wrstn, rrstn, winc, rinc;
    reg [7:0] wdata;
    wire wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;
    integer errors = 0, samples = 0;

    RefModule r(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
        .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref),
        .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule d(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
        .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut),
        .rempty(rempty_dut), .rdata(rdata_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (wfull_ref !== wfull_dut) errors = errors + 1;
            if (rempty_ref !== rempty_dut) errors = errors + 1;
            if (!((^rdata_ref) === 1'bx) && (rdata_ref !== rdata_dut)) errors = errors + 1;
        end
    endtask

    always @(posedge wclk) begin
        #1;
        check;
    end
    always @(posedge rclk) begin
        #1;
        check;
    end

    initial begin
        wrstn = 1'b0; rrstn = 1'b0; winc = 1'b0; rinc = 1'b0; wdata = 8'd0;
        #2 check;
        #10 wrstn = 1'b1;
        #9  rrstn = 1'b1;
        @(negedge wclk);
        winc = 1'b1; wdata = 8'd1;
        repeat (20) begin
            @(negedge wclk);
            wdata = wdata + 8'd1;
        end
        @(negedge wclk);
        winc = 1'b0;
        repeat (4) @(posedge wclk);
        @(negedge rclk);
        rinc = 1'b1;
        repeat (21) @(negedge rclk);
        @(negedge rclk);
        rinc = 1'b0;
        repeat (4) @(posedge rclk);

        fork
            begin
                repeat (300) begin
                    @(negedge wclk);
                    winc = $urandom;
                    wdata = $urandom;
                end
                winc = 1'b0;
            end
            begin
                repeat (300) begin
                    @(negedge rclk);
                    rinc = $urandom;
                end
                rinc = 1'b0;
            end
        join
        repeat (20) @(posedge wclk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
