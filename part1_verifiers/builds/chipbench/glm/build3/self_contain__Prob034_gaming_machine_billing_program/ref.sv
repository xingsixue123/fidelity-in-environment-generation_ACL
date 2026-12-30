module RefModule (
    input wire clk,
    input logic rst_n,
    input logic [9:0] money,
    input logic set,
    input logic boost,
    output logic [9:0] remain,
    output logic yellow,
    output logic red
);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 0;
            yellow <= 0;
            red <= 0;
        end else begin
            if (set) remain <= remain + money;
            else if (remain == 0) remain <= 0;
            else if (boost) begin
                if (remain >= 2) remain <= remain - 2;
            end else begin
                if (remain >= 1) remain <= remain - 1;
            end
            yellow <= ((remain > 0 && remain < 10) || (boost && remain < 2));
            red <= (boost ? (remain < 2) : (remain < 1));
        end
    end
endmodule

