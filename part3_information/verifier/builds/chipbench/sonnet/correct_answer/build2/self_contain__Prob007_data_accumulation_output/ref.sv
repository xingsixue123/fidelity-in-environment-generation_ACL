// Reference model: accumulates every 4 accepted 8-bit inputs, valid/ready on both sides.
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] data_in,
    input        valid_a,
    input        ready_b,
    output       ready_a,
    output reg   valid_b,
    output reg [9:0] data_out
);
    reg [1:0] cnt;                                   // inputs accepted in the current group
    assign ready_a = ~(valid_b & ~ready_b);          // low only while an unconsumed result is pending
    wire accept = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b & ready_b) valid_b <= 1'b0;
            if (accept) begin
                data_out <= ((cnt == 2'd0) ? 10'd0 : data_out) + {2'b00, data_in};
                cnt      <= cnt + 2'd1;
                if (cnt == 2'd3) valid_b <= 1'b1;
            end
        end
    end
endmodule
