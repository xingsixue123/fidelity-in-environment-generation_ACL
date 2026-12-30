module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    input  wire       valid_a,
    input  wire       ready_b,
    output wire       ready_a,
    output reg        valid_b,
    output reg  [9:0] data_out
);

    reg [1:0] cnt;

    assign ready_a = (~valid_b) | ready_b;

    wire in_fire  = valid_a && ready_a;
    wire out_fire = valid_b && ready_b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (in_fire) begin
                cnt <= cnt + 2'd1;
                if (cnt == 2'd0)
                    data_out <= {2'b00, data_in};
                else
                    data_out <= data_out + {2'b00, data_in};
            end

            if (in_fire && (cnt == 2'd3))
                valid_b <= 1'b1;
            else if (out_fire)
                valid_b <= 1'b0;
        end
    end

endmodule
