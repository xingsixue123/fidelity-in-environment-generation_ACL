module RefModule(
    input  wire        clk,
    input  wire        rst,
    input  wire        we_i,
    input  wire [4:0]  waddr_i,
    input  wire [4:0]  raddr_i,
    input  wire [31:0] data_i,
    input  wire [31:0] excepttype_i,
    input  wire [5:0]  int_i,
    input  wire [31:0] current_inst_addr_i,
    input  wire        is_in_delayslot_i,
    output reg  [31:0] data_o,
    output reg  [31:0] count_o,
    output reg  [31:0] compare_o,
    output reg  [31:0] status_o,
    output reg  [31:0] cause_o,
    output reg  [31:0] epc_o,
    output reg  [31:0] config_o,
    output reg  [31:0] prid_o,
    output reg         timer_int_o
);
    localparam [4:0] COUNT=5'd9, COMPARE=5'd11, STATUS=5'd12, CAUSE=5'd13,
                     EPC=5'd14, PRID=5'd15, CONFIG=5'd16;

    always @* begin
        if (rst) data_o = 32'd0;
        else case (raddr_i)
            COUNT:   data_o = count_o;
            COMPARE: data_o = compare_o;
            STATUS:  data_o = status_o;
            CAUSE:   data_o = cause_o;
            EPC:     data_o = epc_o;
            PRID:    data_o = prid_o;
            CONFIG:  data_o = config_o;
            default: data_o = 32'd0;
        endcase
    end

    always @(posedge clk) begin
        if (rst) begin
            count_o <= 32'd0;
            compare_o <= 32'd0;
            status_o <= 32'h10000000;
            cause_o <= 32'd0;
            epc_o <= 32'd0;
            config_o <= 32'h00008000;
            prid_o <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            if (we_i && waddr_i == COUNT) count_o <= data_i;
            else count_o <= count_o + 32'd1;

            if (we_i && waddr_i == COMPARE) begin
                compare_o <= data_i;
                timer_int_o <= 1'b0;
            end else if (compare_o != 32'd0 && count_o == compare_o) begin
                timer_int_o <= 1'b1;
            end

            if (we_i) begin
                case (waddr_i)
                    COMPARE: begin end
                    STATUS: status_o <= data_i;
                    CAUSE:  cause_o[9:8] <= data_i[9:8];
                    EPC:    epc_o <= data_i;
                    default: begin end
                endcase
            end

            cause_o[15:10] <= int_i;

            case (excepttype_i)
                32'h00000001: begin
                    status_o[1] <= 1'b1;
                    cause_o[6:2] <= 5'd0;
                    cause_o[31] <= is_in_delayslot_i;
                    epc_o <= is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;
                end
                32'h00000008, 32'h0000000a, 32'h0000000c, 32'h0000000d: begin
                    status_o[1] <= 1'b1;
                    cause_o[6:2] <= (excepttype_i == 32'h00000008) ? 5'd8 :
                                    (excepttype_i == 32'h0000000a) ? 5'd10 :
                                    (excepttype_i == 32'h0000000c) ? 5'd12 : 5'd13;
                    if (status_o[1] == 1'b0) begin
                        cause_o[31] <= is_in_delayslot_i;
                        epc_o <= is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;
                    end
                end
                32'h0000000e: status_o[1] <= 1'b0;
                default: begin end
            endcase
        end
    end
endmodule
