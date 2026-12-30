`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: serial (valid/ready) to 6-bit parallel (valid only).
// ready_a: 0 in reset, 1 from the first edge after release.  A bit is received at an edge with
// valid_a && ready_a; the 6th bit loads data_b (first bit in bit 0) and raises valid_b for one
// cycle.  rst_n: asynchronous, clears everything (partial word discarded).
module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [5:0] acc;
    reg [2:0] got;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0; valid_b <= 1'b0; data_b <= 6'd0; acc <= 6'd0; got <= 3'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                acc <= {data_a, acc[5:1]};
                if (got == 3'd5) begin
                    data_b  <= {data_a, acc[5:1]};
                    valid_b <= 1'b1;
                    got     <= 3'd0;
                end else
                    got <= got + 3'd1;
            end
        end
    end
endmodule
