`default_nettype wire

// Reference for the 4-value accumulator with valid/ready on both sides.
// The prompt does not say whether rst_n is synchronous or asynchronous, nor what
// data_out is after reset.  The core below therefore uses a synchronous reset and
// the outputs are driven X (don't care) from the falling edge of rst_n until the
// first rising clock edge seen with rst_n low (so both async and sync resets are
// accepted); data_out is X after reset until the first input value is received.
module RefModule (
    input              clk,
    input              rst_n,
    input        [7:0] data_in,
    input              valid_a,
    input              ready_b,
    output             ready_a,
    output             valid_b,
    output       [9:0] data_out
);
    reg [1:0] cnt;      // number of values of the current group already received
    reg       vb;
    reg [9:0] sum;
    reg       rst_pend = 1'b0;   // reset asserted, no clock edge seen yet

    wire rdy  = !vb || ready_b;
    wire take = valid_a && rdy;

    always @(negedge rst_n) rst_pend <= 1'b1;

    always @(posedge clk) begin
        if (!rst_n) begin
            rst_pend <= 1'b0;
            cnt      <= 2'd0;
            vb       <= 1'b0;
            sum      <= 10'bx;          // reset value of data_out not specified
        end else begin
            if (vb && ready_b) vb <= 1'b0;
            if (take) begin
                sum <= (cnt == 2'd0) ? {2'b00, data_in} : sum + {2'b00, data_in};
                cnt <= cnt + 2'd1;
                if (cnt == 2'd3) vb <= 1'b1;
            end
        end
    end

    assign valid_b  = rst_pend ? 1'bx  : vb;
    assign ready_a  = rst_pend ? 1'bx  : rdy;
    assign data_out = rst_pend ? 10'bx : sum;
endmodule
