// Reference model: serial data accumulator (sum of every 4 inputs), valid-ready handshake on both sides.
//   ready_a  = ~(valid_b & ~ready_b)                       (combinational)
//   input accepted at a clock edge iff valid_a && ready_a
//   data_out : running sum, updated at the edge that accepts an input (the first input of a group restarts it)
//   valid_b  : set at the edge that accepts the 4th input of a group, cleared at the first edge with ready_b high
// Reset (active-low): the module returns to its initial state (valid_b = 0, group counter = 0, data_out = 0).
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] data_in,
    input            valid_a,
    input            ready_b,
    output           ready_a,
    output reg       valid_b,
    output reg [9:0] data_out
);
    reg [1:0] k;                       // inputs of the current group already accepted

    assign ready_a = ~(valid_b & ~ready_b);
    wire   take    = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            k        <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b & ready_b)
                valid_b <= 1'b0;
            if (take) begin
                data_out <= ((k == 2'd0) ? 10'd0 : data_out) + {2'b00, data_in};
                k        <= k + 2'd1;
                if (k == 2'd3)
                    valid_b <= 1'b1;
            end
        end
    end
endmodule
