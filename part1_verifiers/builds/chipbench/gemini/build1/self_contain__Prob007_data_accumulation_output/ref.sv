module RefModule (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [7:0] data_in,
    input  logic       valid_a,
    input  logic       ready_b,
    output logic       ready_a,
    output logic       valid_b,
    output logic [9:0] data_out
);
    logic [1:0] cnt;

    assign ready_a = ~valid_b | ready_b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_a && ready_a) begin
                if (cnt == 2'd0) begin
                    data_out <= {2'b00, data_in};
                    cnt      <= 2'd1;
                    valid_b  <= 1'b0;
                end else if (cnt == 2'd3) begin
                    data_out <= data_out + {2'b00, data_in};
                    cnt      <= 2'd0;
                    valid_b  <= 1'b1;
                end else begin
                    data_out <= data_out + {2'b00, data_in};
                    cnt      <= cnt + 2'd1;
                    valid_b  <= 1'b0;
                end
            end else if (valid_b && ready_b) begin
                valid_b <= 1'b0;
            end
        end
    end
endmodule
