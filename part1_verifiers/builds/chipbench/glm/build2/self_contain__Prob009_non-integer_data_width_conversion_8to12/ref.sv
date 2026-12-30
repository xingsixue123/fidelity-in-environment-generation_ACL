module RefModule(
    input clk, rst_n, valid_in, input [7:0] data_in,
    output logic valid_out, output logic [11:0] data_out
);
    logic [1:0] cnt; logic [7:0] first, second;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin cnt<=0; first<=0; second<=0; valid_out<=0; data_out<=0; end
        else begin
            valid_out <= 0;
            if (valid_in) begin
                if (cnt == 0) begin first <= data_in; cnt <= 1; end
                else if (cnt == 1) begin second <= data_in; data_out <= {first,data_in[7:4]}; valid_out <= 1; cnt <= 2; end
                else begin data_out <= {second[3:0],data_in}; valid_out <= 1; cnt <= 0; end
            end
        end
    end
endmodule
