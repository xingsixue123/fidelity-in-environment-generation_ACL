`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input [7:0] data_in,
    input valid_a,
    input ready_b,
    output ready_a,
    output reg valid_b,
    output reg [9:0] data_out
);
    reg [1:0] count;

    assign ready_a = rst_n && !(valid_b && !ready_b);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 2'd0;
            valid_b <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b && ready_b) valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (count == 2'd0) begin
                    data_out <= {2'b00, data_in};
                    count <= 2'd1;
                end else if (count == 2'd3) begin
                    data_out <= data_out + {2'b00, data_in};
                    count <= 2'd0;
                    valid_b <= 1'b1;
                end else begin
                    data_out <= data_out + {2'b00, data_in};
                    count <= count + 2'd1;
                end
            end
        end
    end
endmodule
